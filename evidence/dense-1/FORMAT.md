# dense-1 research format

Integers are little-endian. The archive starts with the eight bytes
'DENSE1\r\n', a 64-bit output size, a 32-bit window in bytes
(1, 4, or 16 MiB), and a 32-bit frame count. The next 255 16-bit
entries form the command table. An unused entry is zero.

Each frame starts with four 32-bit sizes for the decoded frame,
commands, offsets and literals. Decoded frames contain at most 32 MiB.
The command bytes follow, then the offset bytes, four offset-padding
bytes, the literal bytes, and 16 literal-padding bytes. Stream sizes
exclude padding. Frames share the command table and reset their match
history and repeat distance.

An ordinary command is one byte indexing the table. Byte 255 is
followed by an inline 16-bit descriptor. The descriptor's low four
bits give the literal length. The next seven give the match length
(0 or 4–64). The next two give the offset width in bytes. The top
three are zero. A literal-only command has a nonzero literal length,
zero match length and zero offset width.

The decoder emits the literals first. For a match with nonzero offset
width, the unsigned offset field plus 32 is the backward distance.
It covers the selected window inclusively. Width zero repeats the
last explicit distance in the frame. A repeat before the first explicit
distance is invalid. Match copying may overlap after 32 bytes. The
source must begin within the decoded frame and the logical result must
consume every declared command, offset and literal byte.

The encoder keeps the 255 most frequent descriptors, breaking ties
by descriptor value. The AVX2 path uses one 16-byte literal store and
one 32-byte match store for direct match lengths through 32. It tests
the command, literal, offset and output space for a group of four
before taking that path, and checks the match distance for each
command. The exact path handles the remaining commands and checks
their full input and output bounds.
