"""Stream full 8GB eMMC from a rooted Hi3798CV200 STB at full 100Mbps line rate
(~11.3 MB/s) over raw TCP netcat, compressing on the PC side into a .img.gz.

Step 1 (on STB root shell):
    dd if=/dev/block/mmcblk0 bs=1048576 2>/dev/null | busybox nc -l -p 9001

Step 2 (on PC):
    python backup_emmc_fast_nc.py 192.168.3.101 9001 full_emmc.img.gz
"""
import gzip, os, socket, sys, time


def main():
    if len(sys.argv) != 4:
        print("Usage: python backup_emmc_fast_nc.py <stb_ip> <port> <output.img.gz>")
        sys.exit(1)

    host, port, out_path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(15.0)
    sock.connect((host, port))
    print(f"Connected to {host}:{port}, streaming to {out_path} ...", flush=True)

    pos = 0
    t0 = time.time()
    last_log = t0
    with gzip.open(out_path, "wb", compresslevel=1) as gz:
        while True:
            chunk = sock.recv(262144)
            if not chunk:
                break
            gz.write(chunk)
            pos += len(chunk)
            now = time.time()
            if now - last_log >= 15.0:
                mb = pos / (1024 * 1024)
                spd = mb / max(0.1, now - t0)
                print(f"  Received {mb:.1f} MB ({spd:.2f} MB/s)", flush=True)
                last_log = now
    sock.close()
    dt = time.time() - t0
    gz_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"Done: {pos} bytes ({pos/(1024*1024):.2f} MB) in {dt:.1f}s -> {out_path} ({gz_mb:.2f} MB)")


if __name__ == "__main__":
    main()
