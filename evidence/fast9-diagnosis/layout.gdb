set pagination off
set disable-randomization off
break bedecomp
commands
  silent
  printf "compressed_mod_4096=%lu decoded_mod_4096=%lu decoded_bytes=%lu block_bytes=%lu\n", ((unsigned long)$rdi & 4095), ((unsigned long)$rdx & 4095), (unsigned long)$rcx, (unsigned long)$r8
  continue
end
run
