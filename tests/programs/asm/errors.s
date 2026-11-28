# Errors as the runner names them, chosen by the first byte of the instruction data:
#   0  exit with r0 = u64 from instruction data bytes 1..9: the runtime turns a nonzero r0 into an instruction error
#      (Custom(n), a builtin error encoded as n << 32, or InvalidError)
#   1  a load from 0x5_0000_0000, outside every region: ProgramFailedToComplete
#   2  a load past the data of account 0: AccountDataTooSmall if the program may not change the data,
#      InvalidRealloc if it may
#   3  data_len of account 0 set to 4: after exit the runtime rejects the new length unless the program may change
#      the data (ReadonlyDataModified, ExternalAccountDataModified)
#   4  the first byte of account 0's owner set to 1: after exit, ModifiedProgramId unless the program owns the
#      account, it is writable and its data is zeroed
# The examples pass account 0 with 8 bytes of data. Offsets from r1: account 0 at 8, its owner at 48, data_len at 88,
# data at 96 (8 bytes), spare, rent_epoch 10344, instruction data length 10352, instruction data at 10360 (r2).
.globl entrypoint
entrypoint:
  mov64 r4, 0
  mov64 r5, 0
  mov64 r6, 0
  mov64 r7, 0
  mov64 r8, 0
  mov64 r9, 0
  ldxb r3, [r2+0]
  jeq r3, 0, .Lexit_code
  jeq r3, 1, .Loutside
  jeq r3, 3, .Ldata_len
  jeq r3, 4, .Lowner
# op 2: one byte past the account's data, inside its realloc spare
  ldxb r4, [r1+104]
  mov64 r0, 0
  ja .Ldone
.Loutside:
  lddw r5, 0x500000000
  ldxdw r4, [r5+0]
  mov64 r0, 0
  ja .Ldone
.Ldata_len:
  stdw [r1+88], 4
  ldxdw r4, [r1+88]
  mov64 r0, 0
  ja .Ldone
.Lowner:
  stb [r1+48], 1
  ldxb r4, [r1+48]
  mov64 r0, 0
  ja .Ldone
.Lexit_code:
  ldxdw r0, [r2+1]
.Ldone:
  exit
