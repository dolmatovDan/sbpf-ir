"""Generates runner examples: `python3 tests/examples/gen.py`.

Keys are base58 strings of the form Prefix111…; vault is the PDA [b"vault"] of program Cpi111…

asm/: programs from tests/programs/asm for the symbolic machine:
no calls (jumps, loops and memory are allowed), a register is read only after being written (r1, r2 and r10
are written by the VM), results in r1–r9; no accounts, instruction data only where the program reads it (memory).
An example on .v3.so is for a v3-only program (jmp32).

asm-accounts/: asm programs of the same shape with accounts in the input region. A separate directory, so that the
machine's differential tests on asm/ keep passing until the machine supports accounts.
asm-errors/: failing examples of errors.s: nonzero r0, memory access errors, data_len/owner changes rejected after exit
(separate for the same reason; the runtime-rule failures of accounts-write are in asm-accounts/).
"""

import json, struct, os
A='123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
def b58d(s):
    n=0
    for c in s: n=n*58+A.index(c)
    b=n.to_bytes((n.bit_length()+7)//8,'big')
    return b'\0'*(len(s)-len(s.lstrip('1')))+b
def key(prefix):
    for L in range(43,45):
        s=prefix+'1'*(L-len(prefix))
        if len(b58d(s))==32: return s
    raise SystemExit(prefix)
root=os.path.dirname(os.path.abspath(__file__))
def w(path, ex):
    p=os.path.join(root,path); os.makedirs(os.path.dirname(p),exist_ok=True)
    open(p,'w').write(json.dumps(ex,indent=2)+'\n')
u64=lambda x: struct.pack('<Q', x & (2**64-1))
SYS='11111111111111111111111111111111'
NATIVE='NativeLoader1111111111111111111111111111111'
sysacc={"key":SYS,"owner":NATIVE,"lamports":1,"executable":True}

basic=key('Basic')
for name,op,a,b in [("alu64",0,7,3),("alu32",1,0x1FFFFFFF0,0x25),("div",2,100,7),("div-by-zero",2,100,0),
                    ("signed-cmp",3,-5,3),("sum-loop",4,10,0),("rem32",5,-7,3),("bad-op",9,0,0)]:
    w(f"native-basic/{name}.json",{"program":"../../programs/bin/native-basic.v0.so","program_id":basic,
       "instruction_data":(bytes([op])+u64(a)+u64(b)).hex()})
w("native-basic/short-data.json",{"program":"../../programs/bin/native-basic.v0.so","program_id":basic,"instruction_data":"00"})

cpi=key('Cpi'); alice=key('A1ice'); bob=key('Bob')
vault='8tujTm84Dgi5nxEbPbXcrpoCsWgsLYBC4FKiMhsqbqVL'
def cpi_ex(op, frm, signer, lam):
    return {"program":"../../programs/bin/native-cpi.v0.so","program_id":cpi,
            "instruction_data":(bytes([op])+u64(lam)).hex(),
            "accounts":[{"key":frm,"owner":SYS,"lamports":2_000_000,"is_signer":signer,"is_writable":True},
                        {"key":bob,"owner":SYS,"lamports":1_000_000,"is_writable":True},
                        sysacc]}
w("native-cpi/transfer.json",cpi_ex(0,alice,True,100_000))
w("native-cpi/transfer-unsigned.json",cpi_ex(0,alice,False,100_000))
newbie=key('New')
ex=cpi_ex(0,alice,True,1_000)
ex["accounts"][1]={"key":newbie,"owner":SYS,"lamports":0,"is_writable":True}
w("native-cpi/transfer-below-rent.json",ex)
w("native-cpi/vault-transfer.json",cpi_ex(1,vault,False,300_000))
w("native-cpi/vault-wrong-seeds.json",cpi_ex(1,alice,False,300_000))

anchor='Fg6PaFpoGXkYsidMpWTK6W2BeZ7FEfcYkg476zPFsLnS'
auth=key('Auth'); counter=key('Counter'); other=key('Eve')
disc_acc=bytes.fromhex('ffb004f5bcfd7c19'); inc=bytes.fromhex('0b12680968ae3b21')
def anchor_ex(count, by, signer_key):
    data=disc_acc+b58d(auth)+u64(count)
    return {"program":"../../programs/bin/anchor-basic.v0.so","program_id":anchor,
            "instruction_data":(inc+u64(by)).hex(),
            "accounts":[{"key":counter,"owner":anchor,"lamports":1_224_960,"data":data.hex(),"is_writable":True},
                        {"key":signer_key,"owner":SYS,"lamports":1_000_000,"is_signer":True}]}
w("anchor-basic/increment.json",anchor_ex(5,3,auth))
w("anchor-basic/increment-overflow.json",anchor_ex(2**64-1,1,auth))
w("anchor-basic/increment-wrong-authority.json",anchor_ex(5,3,other))

asm=key('Asm')
for name in ["mov","alu64","shift64","alu32","shift32","divmod","endian","jump","loop"]:
    w(f"asm/{name}.json",{"program":f"../../programs/bin/asm-{name}.v0.so","program_id":asm,"instruction_data":""})
# memory reads 9 bytes of instruction data and the program id after them.
w("asm/memory.json",{"program":"../../programs/bin/asm-memory.v0.so","program_id":asm,"instruction_data":"112233445566778899"})
# Only for v3: the example points to .v3.so.
for name in ["jmp32"]:
    w(f"asm/{name}.json",{"program":f"../../programs/bin/asm-{name}.v3.so","program_id":asm,"instruction_data":""})

# accounts-read: A (not writable) and its duplicate (writable: flags of a key are ORed over its entries), then B with
# 5 bytes of data (pad8 = 3) and rent_epoch 5, which the program does not see (it always reads u64::MAX).
w("asm-accounts/accounts-read.json",{"program":"../../programs/bin/asm-accounts-read.v0.so","program_id":asm,
   "instruction_data":"1122334455667788",
   "accounts":[{"key":alice,"owner":SYS,"lamports":1_000_000},
               {"key":alice,"owner":SYS,"lamports":1_000_000,"is_writable":True},
               {"key":bob,"owner":SYS,"lamports":2_000_000,"data":"0102030405","rent_epoch":5}]})

# accounts-write: account 0 (16 bytes of data) gets v in data[0..8] and d0 lamports, account 1 gets d1 lamports.
# The success case moves lamports 0 -> 1 between the program's own account and a foreign writable one; every other
# example breaks one runtime rule and names the error the runner reports (docs/runner.md, memory-notes.md 3.3, 4).
# Rent-exempt minimum: (128 + data_len) * 6960, 1 002 240 for 16 bytes.
def write_ex(d0, d1, own0=True, w0=True, w1=True, l0=2_000_000):
    return {"program":"../../programs/bin/asm-accounts-write.v0.so","program_id":asm,
            "instruction_data":(u64(d0)+u64(d1)+u64(0x1122334455667788)).hex(),
            "accounts":[{"key":alice,"owner":asm if own0 else SYS,"lamports":l0,"data":"00"*16,"is_writable":w0},
                        {"key":bob,"owner":SYS,"lamports":1_000_000,"is_writable":w1}]}
for name,ex in [("accounts-write",write_ex(-100_000,100_000)),
                ("accounts-write-readonly-data",write_ex(-100_000,100_000,w0=False)),       # ReadonlyDataModified
                ("accounts-write-external-data",write_ex(-100_000,100_000,own0=False)),     # ExternalAccountDataModified
                ("accounts-write-readonly-lamports",write_ex(-100_000,100_000,w1=False)),   # ReadonlyLamportChange
                ("accounts-write-external-spend",write_ex(100_000,-100_000)),               # ExternalAccountLamportSpend
                ("accounts-write-unbalanced",write_ex(100_000,0)),                          # UnbalancedInstruction
                ("accounts-write-rent",write_ex(-100_000,100_000,l0=1_050_000))]:           # InsufficientFundsForRent
    w(f"asm-accounts/{name}.json",ex)

# errors: the first byte of instruction data picks the error (tests/programs/asm/errors.s); account 0 has 8 bytes of
# data and is read-only unless the example says otherwise. Exit codes: Custom(6000), a builtin error
# (3 << 32 = InvalidInstructionData) and a code with both halves set, which is not a builtin (InvalidError).
def errors_ex(ix, writable=False, owned=True):
    return {"program":"../../programs/bin/asm-errors.v0.so","program_id":asm,"instruction_data":ix.hex(),
            "accounts":[{"key":alice,"owner":asm if owned else SYS,"lamports":2_000_000,"data":"00"*8,
                         "is_writable":writable}]}
for name,ix,kw in [("exit-custom",b"\0"+u64(6000),{}),
                   ("exit-builtin",b"\0"+u64(3<<32),{}),
                   ("exit-invalid",b"\0"+u64((1<<32)|1),{}),
                   ("access-violation",b"\1",{}),                                 # ProgramFailedToComplete
                   ("data-too-small",b"\2",{}),                                   # AccountDataTooSmall
                   ("read-past-writable-data",b"\2",{"writable":True}),           # InvalidRealloc
                   ("data-len-readonly",b"\3",{}),                                # ReadonlyDataModified
                   ("data-len-external",b"\3",{"writable":True,"owned":False}),   # ExternalAccountDataModified
                   ("owner-readonly",b"\4",{})]:                                  # ModifiedProgramId
    w(f"asm-errors/{name}.json",errors_ex(ix,**kw))
