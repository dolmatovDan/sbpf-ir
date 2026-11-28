# Errors as the runner names them, chosen by the first byte of the instruction data:
#   0  exit with r0 = u64 from instruction data bytes 1..9: the runtime turns a nonzero r0 into an instruction error
#      (Custom(n), a builtin error encoded as n << 32, or InvalidError)
#   1  a load from 0x5_0000_0000, outside every region: ProgramFailedToComplete
#   2  a load past the data of account 0 (read-only, 8 bytes of data): AccountDataTooSmall
# The examples pass account 0 (8 bytes of data, not writable). Offsets from r1: account 0 at 8, its data at 96
# (8 bytes), spare, rent_epoch 10344, instruction data length 10352, instruction data at 10360 (r2).
.globl entrypoint
entrypoint:
  mov64 r4, 0
  mov64 r5, 0
  mov64 r6, 0
  mov64 r7, 0
  mov64 r8, 0
  mov64 r9, 0
  ldxb r3, [r2+0]
  jeq r3, 0, exit_code
  jeq r3, 1, outside
# op 2: one byte past the account's data, inside its realloc spare
  ldxb r4, [r1+104]
  mov64 r0, 0
  ja done
outside:
  lddw r5, 0x500000000
  ldxdw r4, [r5+0]
  mov64 r0, 0
  ja done
exit_code:
  ldxdw r0, [r2+1]
done:
  exit
