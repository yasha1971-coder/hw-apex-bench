set pagination off
set confirm off
set disable-randomization off
python
import gdb

class AllocationReturn(gdb.FinishBreakpoint):
    def __init__(self, size):
        super().__init__(gdb.newest_frame(), internal=True)
        self.size = size

    def stop(self):
        address = int(gdb.parse_and_eval("$rax"))
        buffer = len(allocations) + 1
        allocations.append(address)
        print(f"allocation={buffer} bytes={self.size} mod_4096={address % 4096}")
        return buffer == 3

class LargeMalloc(gdb.Breakpoint):
    def stop(self):
        size = int(gdb.parse_and_eval("$rdi"))
        if size >= 128 * 1024 * 1024:
            AllocationReturn(size)
        return False

allocations = []
LargeMalloc("__libc_malloc", internal=True)
end
run
python
if len(allocations) != 3:
    raise gdb.GdbError("expected three large TurboBench buffers before compression")
end
kill
