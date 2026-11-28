#!/usr/bin/env python3
"""duspack.py list <pack.bin> | unpack <pack.bin> <outdir> | pack <outdir> <pack.bin>

DeckyUpscaler's shader packs (fsr4_shaders.bin, fsr4_shaders_dot2.bin, and the du* measuring packs in the overrides
timing kit) are a flat container of SPIR-V modules:

    offset 0   char[8]   "DUSPACK1"
    offset 8   u32       module count
    per module:
      u8[8]    key       the hash of the AMD module the entry replaces
      u32      size      module size in 32-bit words (not bytes)
      u32[]    words     the SPIR-V module, magic 0x07230203 first

Keys are written in the pack in byte order and are printed here as 16 lowercase hex digits, i.e. the same text the
overrides project uses for shader names (recover_set.py's <hash>.dxil).

`unpack` writes <key>.spv per module plus `pack.order`, the keys in the container's own order. `pack` reads the
<key>.spv files back in that order and reproduces the container exactly: feeding it the output of unpack reproduces
the input byte for byte. Without a pack.order the modules are packed in ascending key order.
"""
import os
import struct
import sys

MAGIC = b'DUSPACK1'
ORDER = 'pack.order'


def die(msg):
    sys.exit(f'duspack: {msg}')


def read_pack(path):
    d = open(path, 'rb').read()
    if d[:8] != MAGIC:
        die(f'{path}: not a DUSPACK1 file (magic {d[:8]!r})')
    n, off, mods = struct.unpack_from('<I', d, 8)[0], 12, []
    for k in range(n):
        if off + 12 > len(d):
            die(f'{path}: truncated at module {k} header')
        key = d[off:off + 8]
        size = struct.unpack_from('<I', d, off + 8)[0]
        off += 12
        if off + 4 * size > len(d):
            die(f'{path}: module {k} ({key.hex()}) size {size} words overruns the file')
        words = d[off:off + 4 * size]
        off += 4 * size
        mods.append((key, words))
    if off != len(d):
        die(f'{path}: {len(d) - off} trailing bytes after {n} modules')
    return mods


def cmd_list(pack):
    mods = read_pack(pack)
    print(f'{pack}: {len(mods)} modules')
    total = 0
    for key, words in mods:
        ok = len(words) % 4 == 0 and words[:4] == b'\x03\x02\x23\x07'
        total += len(words)
        print(f'  {key.hex()}  {len(words):>8} bytes  {"spirv" if ok else "NOT SPIRV-MAGIC"}')
    print(f'  total {total} bytes of module data')


def cmd_unpack(pack, outdir):
    mods = read_pack(pack)
    os.makedirs(outdir, exist_ok=True)
    for key, words in mods:
        open(os.path.join(outdir, key.hex() + '.spv'), 'wb').write(words)
    with open(os.path.join(outdir, ORDER), 'w') as f:
        f.write(''.join(key.hex() + '\n' for key, _ in mods))
    print(f'{pack}: wrote {len(mods)} modules to {outdir}')


def cmd_pack(indir, pack):
    have = {f[:-4]: f for f in os.listdir(indir) if f.endswith('.spv')}
    order_path = os.path.join(indir, ORDER)
    if os.path.exists(order_path):
        order = [l.strip() for l in open(order_path) if l.strip()]
        missing = [k for k in order if k not in have]
        extra = [k for k in have if k not in order]
        if missing or extra:
            die(f'{ORDER} does not match the .spv files (missing {missing}, extra {extra})')
    else:
        order = sorted(have)
    out = bytearray(MAGIC) + struct.pack('<I', len(order))
    for key_hex in order:
        name = have[key_hex]
        key = bytes.fromhex(key_hex)
        if len(key) != 8:
            die(f'{name}: key must be 8 bytes (16 hex digits)')
        words = open(os.path.join(indir, name), 'rb').read()
        if len(words) % 4:
            die(f'{name}: size {len(words)} not a whole number of 32-bit words')
        if words[:4] != b'\x03\x02\x23\x07':
            die(f'{name}: no SPIR-V magic')
        out += key + struct.pack('<I', len(words) // 4) + words
    open(pack, 'wb').write(out)
    print(f'{pack}: wrote {len(order)} modules, {len(out)} bytes')


def main(argv):
    if len(argv) == 2 and argv[0] == 'list':
        return cmd_list(argv[1])
    if len(argv) == 3 and argv[0] == 'unpack':
        return cmd_unpack(argv[1], argv[2])
    if len(argv) == 3 and argv[0] == 'pack':
        return cmd_pack(argv[1], argv[2])
    sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
