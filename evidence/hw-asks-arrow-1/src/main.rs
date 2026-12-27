use parquet::arrow::{arrow_reader::ParquetRecordBatchReaderBuilder, ArrowWriter};
use parquet::basic::{Compression, ZstdLevel};
use parquet::column::page::Page;
use parquet::file::{
    properties::{WriterProperties, WriterVersion},
    reader::{FileReader, SerializedFileReader},
};
use parquet_format::{PageHeader, PageType};
use ruzstd::decoding::FrameDecoder;
use std::{
    env,
    error::Error,
    fs::{self, File},
    hint::black_box,
    io::{self, Cursor},
    path::{Path, PathBuf},
    time::{Duration, Instant},
};
use thrift::protocol::TCompactInputProtocol;

type Result<T> = std::result::Result<T, Box<dyn Error>>;
const LEVELS: [i32; 3] = [1, 3, 9];
const BATCH_ROWS: usize = 8192;
const ROW_GROUP_ROWS: usize = 128 * 1024;
const PAGE_BYTES: usize = 256 * 1024;
const PAGE_ROWS: usize = 20_000;

fn ensure(condition: bool, message: impl Into<String>) -> Result<()> {
    if condition {
        Ok(())
    } else {
        Err(io::Error::new(io::ErrorKind::InvalidData, message.into()).into())
    }
}

fn destination(dir: &Path, level: i32) -> PathBuf {
    dir.join(format!("zstd-{level}.parquet"))
}

fn read_batches(path: &Path) -> Result<parquet::arrow::arrow_reader::ParquetRecordBatchReader> {
    Ok(ParquetRecordBatchReaderBuilder::try_new(File::open(path)?)?
        .with_batch_size(BATCH_ROWS)
        .build()?)
}

fn compare_records(source: &Path, rewritten: &Path) -> Result<u64> {
    let mut before = read_batches(source)?;
    let mut after = read_batches(rewritten)?;
    let mut rows = 0;
    loop {
        match (before.next(), after.next()) {
            (None, None) => break,
            (Some(a), Some(b)) => {
                let a = a?;
                let b = b?;
                ensure(a == b, format!("record mismatch after row {rows}"))?;
                rows += a.num_rows() as u64;
            }
            _ => return Err(io::Error::new(io::ErrorKind::InvalidData, "row count mismatch").into()),
        }
    }
    Ok(rows)
}

fn prepare(source: &Path, dir: &Path) -> Result<()> {
    fs::create_dir_all(dir)?;
    let builder = ParquetRecordBatchReaderBuilder::try_new(File::open(source)?)?;
    let schema = builder.schema().clone();
    let mut writers = Vec::new();
    for level in LEVELS {
        let props = WriterProperties::builder()
            .set_writer_version(WriterVersion::PARQUET_1_0)
            .set_compression(Compression::ZSTD(ZstdLevel::try_new(level)?))
            .set_max_row_group_row_count(Some(ROW_GROUP_ROWS))
            .set_max_row_group_bytes(None)
            .set_data_page_size_limit(PAGE_BYTES)
            .set_data_page_row_count_limit(PAGE_ROWS)
            .set_dictionary_page_size_limit(PAGE_BYTES)
            .set_write_batch_size(1024)
            .build();
        writers.push(ArrowWriter::try_new(
            File::create_new(destination(dir, level))?,
            schema.clone(),
            Some(props),
        )?);
    }
    for batch in builder.with_batch_size(BATCH_ROWS).build()? {
        let batch = batch?;
        for writer in &mut writers {
            writer.write(&batch)?;
        }
    }
    for writer in writers {
        writer.close()?;
    }
    for level in LEVELS {
        let path = destination(dir, level);
        let rows = compare_records(source, &path)?;
        let bytes = fs::read(&path)?;
        let pages = extract_and_verify(&path, &bytes)?;
        print_inventory(level, &bytes, &pages, rows);
    }
    Ok(())
}

struct CompressedPage<'a> {
    payload: &'a [u8],
    raw_bytes: usize,
    dictionary: bool,
}

enum Decoder {
    Native(zstd::bulk::Decompressor<'static>),
    PureRust(FrameDecoder),
}

impl Decoder {
    fn new(native: bool) -> Result<Self> {
        if native {
            Ok(Self::Native(zstd::bulk::Decompressor::new()?))
        } else {
            Ok(Self::PureRust(FrameDecoder::new()))
        }
    }

    fn decode(&mut self, payload: &[u8], output: &mut [u8]) -> Result<usize> {
        match self {
            Self::Native(decoder) => Ok(decoder.decompress_to_buffer(payload, output)?),
            Self::PureRust(decoder) => Ok(decoder.decode_all(payload, output)?),
        }
    }
}

// Current Parquet exposes column chunk byte ranges, but not raw compressed
// page headers. Read the standardized Thrift header within each chunk, and
// independently compare each payload against the real Parquet page reader.
fn extract_and_verify<'a>(path: &Path, bytes: &'a [u8]) -> Result<Vec<CompressedPage<'a>>> {
    let reader = SerializedFileReader::new(File::open(path)?)?;
    let mut pages = Vec::new();
    let mut c = Decoder::new(true)?;
    let mut r = Decoder::new(false)?;
    let mut c_out = Vec::new();
    let mut r_out = Vec::new();
    for group_index in 0..reader.num_row_groups() {
        let group = reader.get_row_group(group_index)?;
        for index in 0..group.num_columns() {
            let column = group.metadata().column(index);
            ensure(matches!(column.compression(), Compression::ZSTD(_)), "non-Zstd column")?;
            let (start, len) = column.byte_range();
            let start = usize::try_from(start)?;
            let len = usize::try_from(len)?;
            let end = start.checked_add(len).ok_or("column range overflow")?;
            let chunk = bytes.get(start..end).ok_or("column range outside Parquet file")?;
            let mut cursor = Cursor::new(chunk);
            let mut native_pages = group.get_column_page_reader(index)?;
            while cursor.position() < len as u64 {
                let header = PageHeader::read_from_in_protocol(&mut TCompactInputProtocol::new(&mut cursor))?;
                let compressed_bytes = usize::try_from(header.compressed_page_size)?;
                let raw_bytes = usize::try_from(header.uncompressed_page_size)?;
                let payload_start = usize::try_from(cursor.position())?;
                let payload_end = payload_start.checked_add(compressed_bytes).ok_or("page end overflow")?;
                let payload = chunk.get(payload_start..payload_end).ok_or("truncated page")?;
                let expected = native_pages.get_next_page()?.ok_or("native page reader exhausted early")?;
                let dictionary = match (&header.type_, &expected) {
                    (PageType::DataPage, Page::DataPage { .. }) => false,
                    (PageType::DictionaryPage, Page::DictionaryPage { .. }) => true,
                    _ => return Err(io::Error::new(io::ErrorKind::InvalidData, "unexpected/mismatched page type").into()),
                };
                ensure(expected.buffer().len() == raw_bytes, "uncompressed page length mismatch")?;
                c_out.resize(raw_bytes, 0);
                r_out.resize(raw_bytes, 0);
                ensure(c.decode(payload, &mut c_out)? == raw_bytes, "native decode length")?;
                ensure(r.decode(payload, &mut r_out)? == raw_bytes, "ruzstd decode length")?;
                ensure(c_out == r_out && c_out.as_slice() == expected.buffer().as_ref(), format!("page byte mismatch at {group_index}/{index}/{payload_start}"))?;
                pages.push(CompressedPage { payload, raw_bytes, dictionary });
                cursor.set_position(payload_end as u64);
            }
            ensure(cursor.position() == len as u64, "column length mismatch")?;
            ensure(native_pages.get_next_page()?.is_none(), "native reader returned extra page")?;
        }
    }
    ensure(!pages.is_empty(), "zero pages")?;
    Ok(pages)
}

fn inventory(pages: &[CompressedPage]) -> (u64, u64, usize) {
    (
        pages.iter().map(|p| p.payload.len() as u64).sum(),
        pages.iter().map(|p| p.raw_bytes as u64).sum(),
        pages.iter().filter(|p| p.dictionary).count(),
    )
}

fn print_inventory(level: i32, bytes: &[u8], pages: &[CompressedPage], rows: u64) {
    let (compressed, raw, dictionary_pages) = inventory(pages);
    println!("INVENTORY\t{level}\t{}\t{}\t{dictionary_pages}\t{compressed}\t{raw}\t{rows}", bytes.len(), pages.len());
}

fn traverse(pages: &[CompressedPage], decoder: &mut Decoder, output: &mut [u8]) -> Result<()> {
    for page in pages {
        let actual = decoder.decode(black_box(page.payload), &mut output[..page.raw_bytes])?;
        ensure(actual == page.raw_bytes, "timed decode length mismatch")?;
        black_box(&output[..actual]);
    }
    Ok(())
}

fn timed_sweeps(pages: &[CompressedPage], decoder: &mut Decoder, output: &mut [u8], min_time: Duration) -> Result<(u64, u128)> {
    let start = Instant::now();
    let mut traversals = 0;
    loop {
        traverse(pages, decoder, output)?;
        traversals += 1;
        let elapsed = start.elapsed();
        if elapsed >= min_time {
            return Ok((traversals, elapsed.as_nanos()));
        }
    }
}

fn bench(path: &Path, level: i32, rounds: usize) -> Result<()> {
    ensure(rounds > 0, "at least one round")?;
    let bytes = fs::read(path)?;
    let pages = extract_and_verify(path, &bytes)?;
    print_inventory(level, &bytes, &pages, 0);
    let (_, raw, _) = inventory(&pages);
    let mut output = vec![0; pages.iter().map(|p| p.raw_bytes).max().unwrap()];
    let mut decoders = [Decoder::new(true)?, Decoder::new(true)?, Decoder::new(false)?, Decoder::new(false)?];
    let labels = ["native0", "native1", "ruzstd0", "ruzstd1"];
    let warmup = Duration::from_millis(250);
    let sample = Duration::from_secs(1);
    println!("ZSTD_VERSION\t{}", zstd::zstd_safe::version_string());
    for round in 0..rounds {
        let ordering = if round % 2 == 0 { [0, 2, 3, 1] } else { [3, 1, 0, 2] };
        for index in ordering {
            let (warm_traversals, warm_ns) = timed_sweeps(&pages, &mut decoders[index], &mut output, warmup)?;
            let (traversals, ns) = timed_sweeps(&pages, &mut decoders[index], &mut output, sample)?;
            println!("OBS\t{level}\t{round}\t{}\t{traversals}\t{ns}\t{}\t{warm_traversals}\t{warm_ns}", labels[index], traversals * raw);
        }
    }
    let final_pages = extract_and_verify(path, &bytes)?;
    ensure(inventory(&final_pages) == inventory(&pages), "inconsistent page inventory")?;
    println!("BYTE_EXACT\t{level}\t{}", final_pages.len());
    Ok(())
}

fn main() -> Result<()> {
    let args: Vec<_> = env::args().collect();
    match args.as_slice() {
        [_, mode, source, directory] if mode == "prepare" => prepare(Path::new(source), Path::new(directory)),
        [_, mode, path, level, rounds] if mode == "bench" => bench(Path::new(path), level.parse()?, rounds.parse()?),
        _ => Err(io::Error::new(io::ErrorKind::InvalidInput, "usage: arrow-zstd-pages prepare INPUT.parquet OUTDIR | bench FILE.parquet LEVEL ROUNDS").into()),
    }
}
