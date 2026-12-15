"""Convert Mozilla/curl cacert.pem into an Android /system/etc/security/cacerts/
archive (using OpenSSL -subject_hash_old format) to fix modern HTTPS (Let's Encrypt
ISRG Root X1/X2, Google Trust Services, DigiCert G2, etc.) on Android 5.1.

Run in Linux / WSL (requires openssl):
    curl -sSL -o cacert.pem https://curl.se/ca/cacert.pem
    python3 gen_android5_cacerts.py cacert.pem cacerts_new.tar.gz

Install on rooted Android 5.1 STB:
    adb push cacerts_new.tar.gz /data/local/tmp/
    adb shell "mount -o remount,rw /system && busybox tar -xzf /data/local/tmp/cacerts_new.tar.gz -C /system/etc/security/cacerts/ && chmod 644 /system/etc/security/cacerts/* && chown 0:0 /system/etc/security/cacerts/* && sync && mount -o remount,ro /system"
"""
import os, re, subprocess, sys, tarfile, tempfile


def main():
    if len(sys.argv) != 3:
        print("Usage: python3 gen_android5_cacerts.py <cacert.pem> <out.tar.gz>")
        sys.exit(1)

    src, tar_out = sys.argv[1], sys.argv[2]
    data = open(src, "r", encoding="utf-8").read()
    pems = re.findall(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", data, re.S)
    print(f"Found {len(pems)} certificates in {src}")

    counts = {}
    with tempfile.TemporaryDirectory() as tmp:
        for pem in pems:
            h = subprocess.check_output(
                ["openssl", "x509", "-inform", "PEM", "-subject_hash_old", "-noout"],
                input=pem.encode(),
            ).decode().strip()
            idx = counts.get(h, 0)
            counts[h] = idx + 1
            out = os.path.join(tmp, f"{h}.{idx}")
            with open(out, "w", encoding="utf-8", newline="\n") as f:
                f.write(pem.strip() + "\n")

        with tarfile.open(tar_out, "w:gz") as tf:
            for fn in sorted(os.listdir(tmp)):
                full = os.path.join(tmp, fn)
                ti = tf.gettarinfo(full, arcname=fn)
                ti.uid = 0
                ti.gid = 0
                ti.mode = 0o644
                with open(full, "rb") as f:
                    tf.addfile(ti, f)
    print(f"Packed {len(pems)} Android CA certs -> {tar_out} ({os.path.getsize(tar_out)} bytes)")


if __name__ == "__main__":
    main()
