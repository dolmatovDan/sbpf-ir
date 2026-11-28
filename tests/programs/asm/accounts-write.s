# Writes to accounts in the input region: the first 8 bytes of account 0's data and the lamports of accounts 0
# and 1. The examples pass two accounts (account 0 with 16 bytes of data, account 1 with none) and 24 bytes of
# instruction data: u64 d0 | u64 d1 | u64 v. The program adds d0 and d1 to the lamports (a decrease is a negative
# delta modulo 2^64) and stores v into the data. Whether that is allowed is decided by the runtime: a store into
# data the program may not change fails in the VM, lamport changes are checked after exit. Offsets from r1:
#   8      account 0: lamports 80, data_len 88, data 96 (16 bytes), spare, rent_epoch 10352
#   10360  account 1: lamports 10432, data_len 10440, data 10448 (empty), spare, rent_epoch 20688
#   20696  u64 instruction data length, then the instruction data at 20704 (r2)
# Every write is read back into a register: the runner returns registers, not memory.
.globl entrypoint
entrypoint:
  ldxdw r3, [r2+0]
  ldxdw r4, [r2+8]
  ldxdw r5, [r2+16]
  stxdw [r1+96], r5
  ldxdw r6, [r1+80]
  add64 r6, r3
  stxdw [r1+80], r6
  ldxdw r7, [r1+10432]
  add64 r7, r4
  stxdw [r1+10432], r7
  ldxdw r8, [r1+96]
  ldxdw r9, [r1+80]
  ldxdw r1, [r1+10432]
  mov64 r0, 0
  exit
