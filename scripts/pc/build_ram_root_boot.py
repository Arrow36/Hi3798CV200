"""Patch a stock unsigned ANDROID! boot/kernel image in RAM-only mode to enable
root serial console (/system/bin/sh on ttyAMA0) and root network ADB (TCP 5555)
without modifying a single byte of eMMC.

Usage:
    python build_ram_root_boot.py kernel_10m.img kernel_ram_root.img
"""
import struct, gzip, sys


def align(x: int, p: int) -> int:
    return ((x + p - 1) // p) * p


def main():
    if len(sys.argv) != 3:
        print("Usage: python build_ram_root_boot.py <input_kernel.img> <output_ram_root.img>")
        sys.exit(1)

    src, dst = sys.argv[1], sys.argv[2]
    data = open(src, "rb").read()
    assert data[:8] == b"ANDROID!", "Input is not an ANDROID! boot image"

    ksize, kaddr, rsize, raddr, ssize, saddr, tags, psize = struct.unpack("<8I", data[8:40])
    koff = psize
    roff = koff + align(ksize, psize)
    cpio = gzip.decompress(data[roff : roff + rsize])

    entries = []
    pos = 0
    while pos + 110 <= len(cpio):
        hdr = cpio[pos : pos + 110]
        assert hdr[:6] == b"070701", f"Unexpected cpio magic at {pos}"
        filesize = int(hdr[54:62], 16)
        namesize = int(hdr[94:102], 16)
        name_bytes = cpio[pos + 110 : pos + 110 + namesize]
        name = name_bytes[:-1].decode("utf-8", errors="replace")
        data_start = align(pos + 110 + namesize, 4)
        fdata = cpio[data_start : data_start + filesize]
        pos = align(data_start + filesize, 4)
        entries.append((hdr, name_bytes, name, fdata))
        if name == "TRAILER!!!":
            break

    new_cpio = bytearray()
    for hdr, name_bytes, name, fdata in entries:
        if name == "default.prop":
            txt = fdata.decode("utf-8")
            add = "\nro.adb.secure=0\nservice.adb.tcp.port=5555\npersist.service.adb.enable=1\n"
            fdata = (txt.rstrip() + add).encode("utf-8")
        elif name == "init.rc":
            txt = fdata.decode("utf-8")
            txt = txt.replace(
                "service console /system/bin/sh\n    class core\n    console\n    disabled",
                "service console /system/bin/sh\n    class core\n    console",
            )
            txt = txt.replace(
                "#service adbd /sbin/adbd --root_seclabel=u:r:su:s0\n"
                "#    class core\n"
                "#    socket adbd stream 660 system system\n"
                "#    disabled\n"
                "#    seclabel u:r:adbd:s0",
                "service adbd /sbin/adbd\n"
                "    class core\n"
                "    socket adbd stream 660 system system",
            )
            fdata = txt.encode("utf-8")

        new_hdr = hdr[:54] + f"{len(fdata):08x}".encode("ascii") + hdr[62:]
        new_cpio.extend(new_hdr)
        new_cpio.extend(name_bytes)
        while len(new_cpio) % 4 != 0:
            new_cpio.append(0)
        new_cpio.extend(fdata)
        while len(new_cpio) % 4 != 0:
            new_cpio.append(0)

    new_ramdisk = gzip.compress(bytes(new_cpio), compresslevel=6)
    header = bytearray(data[:psize])
    struct.pack_into("<I", header, 16, len(new_ramdisk))

    out = bytearray()
    out.extend(header)
    out.extend(data[koff : koff + align(ksize, psize)])
    out.extend(new_ramdisk)
    out.extend(b"\x00" * (align(len(new_ramdisk), psize) - len(new_ramdisk)))

    with open(dst, "wb") as f:
        f.write(out)
    print(f"Wrote {dst} ({len(out)} bytes; ramdisk {rsize} -> {len(new_ramdisk)} bytes)")


if __name__ == "__main__":
    main()
