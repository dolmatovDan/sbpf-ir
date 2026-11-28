# Accounts in the input region (ABI v1, agave 4.3 with direct mapping and SIMD-0449), read through r1 and r2.
# The example passes three entries: A (not writable), a duplicate of A (writable), B (5 bytes of data, rent_epoch 5),
# and 8 bytes of instruction data. Offsets from r1:
#   0      u64 number of entries = 3
#   8      A: flags (0xFF, is_signer, is_writable, executable, 4 zeros), key 16, owner 48, lamports 80, data_len 88,
#          data 96 (empty), realloc spare 10240 bytes (unmapped), rent_epoch 10336
#   10344  duplicate of A: index of the first entry (0) and 7 zeros
#   10352  B: flags, key 10360, owner 10392, lamports 10424, data_len 10432, data 10440 (5 bytes), spare,
#          pad8 3 bytes, rent_epoch 20688 (= 10440 + 5 + 10240 + 3)
#   20696  u64 instruction data length, then the instruction data at 20704 (r2), the program id at 20712
#   20744  account pointers (SIMD-0449): one u64 per entry, the address of its 0xFF byte; a duplicate points to
#          its original
# Each value is read into a register: the runner returns registers, not memory. Values overwritten by a later
# load are still compared in the trace.
.globl entrypoint
entrypoint:
# pointers of A and B (the duplicate's pointer goes to r1 at the end), then the number of entries
  ldxdw r3, [r1+20744]
  ldxdw r3, [r1+20760]
  ldxdw r3, [r1+0]
# A: flags (is_writable is 1: flags of a repeated key are ORed over its entries), lamports, data_len
  ldxdw r4, [r1+8]
  ldxdw r5, [r1+80]
  ldxdw r6, [r1+88]
# the duplicate entry, then B: data_len, data (the region is 5 bytes long, so 4 + 1), rent_epoch (always u64::MAX)
  ldxdw r6, [r1+10344]
  ldxdw r6, [r1+10432]
  ldxw r7, [r1+10440]
  ldxb r8, [r1+10444]
  ldxdw r8, [r1+20688]
# instruction data through r2 and the program id right after it; r1 last, it is the base until then
  ldxdw r9, [r2+0]
  ldxdw r2, [r2+8]
  ldxdw r1, [r1+20752]
  mov64 r0, 0
  exit
