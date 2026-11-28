#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Section append and PE checksum follow the overrides project's dll/patch_upscaler_dll.py (GPL-2.0-or-later); table lookup
# follows its dll/recover_set.py.
"""repatch.py [--name NEW] <AMD 4.1.1.2740 DLL> <patched DLL> <replacement-dir> <out.dll>

Swaps shaders inside an already patched upscaler DLL (for example the released 4.1.2l-lossy-igpu-r2 / lt15), keeping
everything else that DLL changed (its code patches, its in-place shaders, its .fsr4 section). The overrides project's
patch_upscaler_dll.py only takes AMD's own DLL, and rebuilding lt15 from AMD's DLL plus lt15's recovered shader set does
not give lt15: the release also patches AMD's code (.text) and data.

<replacement-dir> holds <hash>.dxil files named after the hash of the AMD shader whose table entry they replace (the names
the overrides project's recover_set.py writes). Each table entry is found through AMD's DLL: the patched DLL keeps AMD's
shader table where it is and only rewrites (size, pointer). A replacement that fits where the entry points now is written
there; a larger one goes into a new section, .fsr5. --name NEW changes the version name the DLL reports, in place (NEW at
most as long as the current name).
"""
import hashlib
import os
import re
import struct
import sys

args = sys.argv[1:]
new_name = None
if args[:1] == ['--name']:
    new_name, args = args[1].encode(), args[2:]
if len(args) != 4:
    sys.exit(__doc__)
amd_path, base_path, rdir, dst = args


def die(msg):
    sys.exit(f'repatch: {msg}')


def pe_info(d):
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    osz = struct.unpack_from('<H', d, pe + 20)[0]
    opt = pe + 24
    secs = []
    for k in range(nsec):
        o = opt + osz + 40 * k
        name = bytes(d[o:o + 8]).rstrip(b'\0').decode()
        vsize, va, rsize, roff = struct.unpack_from('<IIII', d, o + 8)
        secs.append((name, va, vsize, roff, rsize))
    return pe, opt, osz, nsec, struct.unpack_from('<Q', d, opt + 24)[0], secs


amd = open(amd_path, 'rb').read()
d = bytearray(open(base_path, 'rb').read())
_, _, _, _, abase, asec = pe_info(amd)
pe, opt, osz, nsec, base, secs = pe_info(d)
if any(s[0] == '.fsr5' for s in secs):
    die('this DLL already has a .fsr5 section: repatch the DLL it was made from')
sect_align, file_align = struct.unpack_from('<II', d, opt + 32)
size_of_headers = struct.unpack_from('<I', d, opt + 60)[0]


def va_of(off, b, ss):
    s = next(s for s in ss if s[3] <= off < s[3] + s[4])
    return b + s[1] + off - s[3]


def off_of(va):
    rva = va - base
    s = next((s for s in secs if s[1] <= rva < s[1] + max(s[2], s[4])), None)
    if s is None:
        die(f'pointer {va:#x} is in no section of {base_path}')
    return s[3] + rva - s[1]


repl = {f[:-5]: open(os.path.join(rdir, f), 'rb').read() for f in sorted(os.listdir(rdir)) if f.endswith('.dxil')}
if not repl:
    die(f'no .dxil files in {rdir}')
for h, blob in repl.items():
    if blob[:4] != b'DXBC' or struct.unpack_from('<I', blob, 24)[0] != len(blob):
        die(f'{h}.dxil is not a DXIL container')

# --- each AMD shader's table entry (its position is the same in the patched DLL)
adata = next(s for s in asec if s[0] == '.data')
dlo, dhi = adata[3], adata[3] + adata[4]
entries = {}
pos = 0
while (pos := amd.find(b'DXBC', pos)) >= 0:
    size = struct.unpack_from('<I', amd, pos + 24)[0]
    h = amd[pos + 4:pos + 20].hex()
    if h in repl and 32 < size < 5_000_000 and re.search(rb'fsr4_model_v07_fp8_no_scale_', amd[pos:pos + size]):
        ptr = struct.pack('<Q', va_of(pos, abase, asec))
        refs = []
        r = dlo
        while (r := amd.find(ptr, r, dhi)) >= 0:
            refs.append(r)
            r += 1
        if len(refs) != 1:
            die(f'shader {h}: expected one table entry in AMD\'s DLL, found {len(refs)}')
        entries[h] = refs[0]
    pos += 4
missing = sorted(set(repl) - set(entries))
if missing:
    die('no AMD shader with these hashes: ' + ', '.join(missing))

# --- swap
appended, moved, same = bytearray(), [], 0
for h, ref in sorted(entries.items()):
    blob = repl[h]
    cur_size = struct.unpack_from('<Q', d, ref - 8)[0]
    cur_off = off_of(struct.unpack_from('<Q', d, ref)[0])
    if bytes(d[cur_off:cur_off + cur_size]) == blob:
        same += 1
        continue
    if len(blob) <= cur_size:
        d[cur_off:cur_off + cur_size] = blob + bytes(cur_size - len(blob))
        struct.pack_into('<Q', d, ref - 8, len(blob))
        print(f'{h}: replaced in place ({cur_size} -> {len(blob)} bytes)')
    else:
        while len(appended) % 16:
            appended.append(0)
        moved.append((h, ref, len(appended), len(blob), cur_size))
        appended += blob

if new_name:
    m = re.search(rb'4\.1\.[0-9][0-9A-Za-z.\-]*\0', bytes(d[next(s for s in secs if s[0] == '.fsr4')[3]:]))
    if not m:
        die('the version name was not found in .fsr4')
    at = next(s for s in secs if s[0] == '.fsr4')[3] + m.start()
    old = m.group()[:-1]
    if len(new_name) > len(old):
        die(f'--name: "{new_name.decode()}" is longer than the current name "{old.decode()}"')
    d[at:at + len(old)] = new_name + bytes(len(old) - len(new_name))
    print(f'version name: {old.decode()} -> {new_name.decode()}')

if appended:
    sec_table = opt + osz
    if sec_table + 40 * (nsec + 1) > size_of_headers:
        die('no room for another section header')
    last = max(secs, key=lambda s: s[1])
    va = -(-(last[1] + max(last[2], last[4])) // sect_align) * sect_align
    roff = -(-max(max(s[3] + s[4] for s in secs), len(d)) // file_align) * file_align
    rsize = -(-len(appended) // file_align) * file_align
    d += bytes(roff - len(d)) + appended + bytes(rsize - len(appended))
    o = sec_table + 40 * nsec
    d[o:o + 40] = struct.pack('<8sIIIIIIHHI', b'.fsr5', len(appended), va, rsize, roff, 0, 0, 0, 0, 0x40000040)
    struct.pack_into('<H', d, pe + 6, nsec + 1)
    struct.pack_into('<I', d, opt + 56, -(-(va + len(appended)) // sect_align) * sect_align)   # SizeOfImage
    struct.pack_into('<I', d, opt + 8, struct.unpack_from('<I', d, opt + 8)[0] + rsize)        # SizeOfInitializedData
    for h, ref, off, n, old in moved:
        struct.pack_into('<Q', d, ref - 8, n)
        struct.pack_into('<Q', d, ref, base + va + off)
        print(f'{h}: moved to .fsr5 ({old} -> {n} bytes)')

# PE checksum (as patch_upscaler_dll.py)
struct.pack_into('<I', d, opt + 64, 0)
s = 0
for (w,) in struct.iter_unpack('<H', bytes(d) + (b'\0' if len(d) % 2 else b'')):
    s += w
    s = (s & 0xffff) + (s >> 16)
struct.pack_into('<I', d, opt + 64, ((s & 0xffff) + (s >> 16) & 0xffff) + len(d))

open(dst, 'wb').write(d)
print(f'{len(entries) - same} swapped, {same} already equal; wrote {dst} ({len(d)} bytes, sha256 {hashlib.sha256(d).hexdigest()[:16]}...)')
