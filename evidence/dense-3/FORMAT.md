# Dense-3 fixed2 wire format

The archive starts with `DENSE3\r\n`, its little-endian `uint64_t`
uncompressed size, a `uint32_t` window in bytes, and a `uint32_t` frame
count. The next 255 `uint16_t` descriptors use the dense-1 fields for
literal count, match length and total explicit offset width. Code 255
selects an escaped descriptor. Frames share the command table and start
with empty output history.

Each frame has five `uint32_t` fields for decoded length and the byte
lengths of commands, escaped descriptors, offset suffixes and literals.
The four streams follow in that order. There are four padding bytes after
commands and after offset suffixes, and sixteen after literals. Padding
is included in archive sizes and excluded from the stream size fields.

Each command is exactly two bytes. The first byte indexes the command
table or consumes one `uint16_t` descriptor from the escape stream.
The second carries the low byte of the offset field. The descriptor
determines whether the offset suffix has zero, one or two bytes. An
explicit distance is the complete little-endian offset plus 32. Width
zero carries a repeated distance for a match, and no distance for a
literal-only command. Each frame's first match needs an explicit distance.

The AVX2 path checks space for a group of four commands and uses a
conservative source bound computed when entering that group. Direct
commands copy one 16-byte literal vector and one 32-byte match vector
while advancing the logical lengths. A command whose source would need
a larger bound goes through the exact path. That path also handles
escapes, long or literal-only records and the tail of a frame. Invalid
distances and stream-size mismatches fail decoding.

`reprice.py` reuses the dense-1 parser with two bytes for a command and
one less separate byte for each explicit offset. Its literal-only cost
charges two command bytes per 15 literals. The parser's transition cost
does not include escape descriptors because the table is built after
parsing. The finished archive size includes those descriptors.
