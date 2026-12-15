# Hi3798CV200 广电融合网关机顶盒改造全记录（HDC6910-90 / DVC-8178）

将两台 2017 年产江苏有线（苏州广电）**Hi3798CV200** 融合网关机顶盒——**银河电子 `HDC6910-90`** 与 **四川九洲 `DVC-8178`**——完整无损备份、开启永久 Root 无线 ADB、交叉编译外置 USB Wi-Fi 驱动、升级 2026 系统根证书，并改造成纯净高速电视盒子的全流程文档与工具脚本。

> **免责与安全声明**：本仓库不包含任何个人 Wi-Fi 密码、直播源 URL/Token、设备序列号/MAC 或运营商原厂固件镜像。刷机有风险，动手前请务必先完成全盘备份，且**切勿随意刷写 `fastboot` 分区**。

---

## 一、两台设备硬件与系统对比

| 项目 | 银河 `HDC6910-90` | 九洲 `DVC-8178`（主板 `GJZ7.820.11115-V2.0`） |
| :--- | :--- | :--- |
| **主芯片 SoC** | 海思 `Hi3798CV200`（4 核 ARMv7 32-bit, Mali-T720） | 海思 `Hi3798CV200`（完全同芯） |
| **内存 RAM** | 2 GB DDR3 | **2 GB DDR4-2133** |
| **闪存 eMMC** | 8 GB eMMC（7,456 MB，20 分区） | 8 GB eMMC 5.1（7,456 MB，21 分区） |
| **内核 & 系统** | `Linux 3.18.24_hi3798cv2x` · Android 5.1.1 (API 22) | `Linux 3.18.24_hi3798cv2x` · Android 5.1.1 (API 22) |
| **SELinux / RTC** | `selinux=disabled` · 无硬件 RTC（断电归 1970） | `selinux=disabled` · 无硬件 RTC（断电归 1970） |
| **内置路由小板** | Realtek 无线路由小板（`192.168.3.1`，接 `eth1`） | **联发科 `MT7628NN` + 64MB DDR2**（`192.168.3.1`，接 `eth0`） |
| **内置同轴猫** | Cable Modem（接 `eth0`） | 博通 `BCM3349`（DOCSIS 2.0，8MB RAM / 2MB Flash，接 `eth1`） |
| **Fastboot `Ctrl+C`** | **硬编码锁死**（需用 HiBurn 线刷） | **未锁死**（可直接 `Ctrl+C` 进 `fastboot#` 并用内存无损引导） |
| **Fastboot 外部网口** | `ethact = 1` | `ethact = 0` |
| **USB 3.0 实测** | 5000 Mbps（读 ~154 MB/s，写 ~93 MB/s） | 支持 USB 3.0 / USB 2.0 |

### 融合网关内部网络拓扑

```text
  同轴电视线 ──► [ 同轴猫 BCM3349 ] ──(DOCSIS宽带)──► [ 路由小板 MT7628NN / Realtek ]
                      │                                     ├── WiFi AP (2.4G)
                      │ (DVB-C 直播)                        ├── 机身 RJ45 (LAN口, 带DHCP!)
                      ▼                                     └── 内部网口 ──► [ 海思 Hi3798CV200 ]
               [ 海思高频头 ]                                                      ▲
                                                                                   │
                                                        USB MT7601U 无线网卡 (ra0) ─┘ ◄── 改造后走这里上外网
```

> **注意**：机身背后的 RJ45 网口连接在内置路由小板的 **LAN 交换芯片**上，且小板自带 DHCP（`192.168.3.1`）。**切勿直接把家里主路由器的网线插进机身网口**，否则会导致家庭局域网双 DHCP 冲突。最干净的做法是走海思主板的 USB 口（接外置 USB 无线/有线网卡），或将来给 `DVC-8178` 的 `MT7628NN` 小板刷开源 OpenWrt/Padavan 改为 WAN 口或无线中继。

---

## 二、TTL 串口定位与接线

- 使用 **CH343 USB-TTL**（波特率 `115200 8N1`，模块开关务必拨到 **`TTL`** 档，**绝对不要接 3.3V/5V 供电脚**）。
- **防呆找脚法**：断电用万用表找 `GND`，通电前**只接 `GND` + USB-TTL 的 `RXD`**（纯高阻输入，碰到 3.3V 也不会烧板）依次试探找主板 `TX`；确定 `TX` 后，断电测剩余两脚对地电阻，阻值大的才是主板 `RX`（接 USB-TTL 的 `TXD`）。
- **`HDC6910-90`**：主板 `CON1` 4-pin 座（底脚 GND，中间两脚 TX/RX 交叉）。
- **`DVC-8178`**：
  - **大散热片正上方横向 4-pin 白色座**：海思主串口（左 1 = `GND`，左 4 = 主板 `TX`，左 3 = 主板 `RX`，左 2 = `3.3V` 悬空）；
  - 左侧竖向 4-pin 座为博通 `BCM3349` 同轴猫串口（115200）；
  - 左上角 3-pin 座为前面板背光灯；`MT7628NN` 小板上的 `J2` 有 3 脚接地，非串口。

---

## 三、零写入拿 Root 与 11.3 MB/s 高速全盘备份

### 1. `DVC-8178`：纯内存无损 Root 引导（推荐，零写入闪存）
因为 `DVC-8178` 未锁 `Ctrl+C`，可在 `fastboot#` 下完全不改闪存直接拿 Root：
1. 开机串口发 `Ctrl+C` 停在 `fastboot#`，设 `setenv ethact 0; setenv ipaddr 192.168.3.102; setenv serverip 192.168.3.100`；
2. 拉取原机 `kernel` 前 10MB（`mmc read 0 0x1FFBFC0 0x4B000 0x5000` → `tftp 0x1FFBFC0 kernel_10m.img 0xA00000`）；
3. 用 [`scripts/pc/build_ram_root_boot.py`](scripts/pc/build_ram_root_boot.py) 解包 `ANDROID!` ramdisk，开启 `service console` 与 `service adbd`（`ro.adb.secure=0`、`service.adb.tcp.port=5555`），生成 `kernel_ram_root.img`；
4. `tftp 0x1FFBFC0 kernel_ram_root.img` → `bootm 0x1FFBFC0` 从内存启动，直接获得 `uid=0(root)` 串口 Shell 与 `192.168.3.101:5555` Root ADB。

### 2. `HDC6910-90`：HiBurn 线刷开 Root ADB
- `HDC6910-90` 的 `fastboot` 硬编码忽略 `Ctrl+C`：使用 HiBurn（`烧写 eMMC` 标签页，**Programmer 文件留空**，配置 `ethact 1` + 导入 [`partitions/hdc6910-90_emmc_partitions.xml`](partitions/hdc6910-90_emmc_partitions.xml)），先回读 `system.img`，在 WSL 中挂载修改 `build.prop`（`ro.adb.secure=0`、`persist.sys.fpk.enforce=false`、`service.adb.tcp.port=5555`）并向 `/system/etc/init.bigfish.sh` 添加 `busybox setsid /sbin/adbd >/dev/null 2>&1 &`，再刷回 `system.img`。

### 3. 绕过 `adbd` 瓶颈：11.3 MB/s 满速整盘备份
`adb pull` + 盒子端 `gzip` 受 CPU 和 4KB 分块限制仅 1.1~1.8 MB/s；改用裸 TCP `nc` + **电脑端实时压缩**可跑满百兆线速 **`11.30 MB/s`**（7,456 MB 整盘仅需约 11 分钟，压缩后约 1.2~1.8 GB）：

```bash
# 1) 在盒子 Root Shell 执行：
dd if=/dev/block/mmcblk0 bs=1048576 2>/dev/null | busybox nc -l -p 9001

# 2) 在电脑执行：
python scripts/pc/backup_emmc_fast_nc.py 192.168.3.101 9001 full_emmc.img.gz
```

---

## 四、MT7601U（`148F:760B`）USB 无线网卡驱动编译与联网

两台盒子内核完全一致（`vermagic=3.18.24_hi3798cv2x SMP mod_unload ARMv7 p2v8 `），本仓库已直接提供编译验证通过的驱动模块：[`drivers/mt7601u/mt7601Usta.ko`](drivers/mt7601u/mt7601Usta.ko)。

### 编译过程中的 5 个关键踩坑与修复
1. **`_GLOBAL_OFFSET_TABLE_` 未知符号**：编译内核模块时必须加 `KCFLAGS="-fno-pic -fno-pie"`（使用 LineageOS `arm-linux-androideabi-gcc-4.9.x` + `leandrotsampa/hisilicon-kernel3` `hi3798cv200_android_defconfig`）。
2. **`probe failed with error -1`（内存分配失败）**：将驱动 `RTUSB_URB_ALLOC_BUFFER`（`include/os/rt_linux.h` 与 `os/linux/rt_usb_util.c`）中的 `GFP_ATOMIC` 改为 `GFP_KERNEL`。
3. **内置 WPA2-PSK 握手被阻塞**：在 `os/linux/config.mk` 中关闭 `HAS_WPA_SUPPLICANT=n` 与 `HAS_NATIVE_WPA_SUPPLICANT_SUPPORT=n`，改由驱动直接读取 `/system/etc/Wireless/RT2870STA/RT2870STA.dat`。
4. **路由器加密模式**：2.4G Wi-Fi 必须设为**纯 WPA2-PSK (AES)**，不能用 WPA2/WPA3 混合模式。
5. **Android 5.1 `netd` DNS 与网络号冲突**：
   - 手动 `dhcpcd ra0` 后必须通过 `ndc` 注册路由与 DNS，否则 `ping` 域名会报 `unknown host`；
   - **`DVC-8178` 特别注意**：同轴猫 `eth1` 已占用 `netd` 网络号 `100`，`ra0` 必须改用 **`105`**（参见 [`scripts/stb/start_wifi_and_apps.example.sh`](scripts/stb/start_wifi_and_apps.example.sh)）。
6. **无 RTC 时钟归零导致 HTTPS 失败**：开机脚本通过阿里云公网 NTP IP（`busybox ntpd -n -q -p 203.107.6.88`）自动校时，无需依赖 DNS。

---

## 五、Android 5.1 系统现代化与 App 适配

### 1. 更新 2026 系统根证书（解决全系统 HTTPS 报错）
Android 5.1 出厂证书库缺少 Let's Encrypt (`ISRG Root X1/X2`)、Google Trust Services (`GTS Root R1-R4`) 等现代根证书。使用 [`scripts/pc/gen_android5_cacerts.py`](scripts/pc/gen_android5_cacerts.py) 将最新 Mozilla `cacert.pem` 转为 Android `-subject_hash_old` 格式推入 `/system/etc/security/cacerts/`（扩充至 244 个系统根证书）。

### 2. 精简系统 & 保留原装遥控器与设置
- 执行 [`scripts/stb/debloat_packages.sh`](scripts/stb/debloat_packages.sh) 可逆禁用 13~19 个运营商广告、OTA、采集和同轴应用；
- **关键坑 1**：禁用 `com.ipanel.apps.loading` 后 `sys.boot_completed` 不会置 `1`，需在开机脚本中轮询 `am start` 拉起桌面（见 `start_wifi_and_apps.example.sh`）；
- **关键坑 2**：`/system/etc/init.bigfish.sh` 中必须保留 `tvsserver` 和 `camanagerserver`，否则 `com.ipanel.join.jiangsu.setting`（江苏有线设置）无法打开；可注释掉耗时的 `sleep 20`、`pcscd`、`prefetcherserver`。

### 3. 桌面、直播与点播生态
- **桌面**：**Aerial v2.29**（`app.orchard.tv`），并通过修改 `/data/data/app.orchard.tv/shared_prefs/weather.xml`（设 `located_at` 为 2100 年时间戳）锁定城市天气定位。
- **直播**：[**Arrow36/lite-tv-live**](https://github.com/Arrow36/lite-tv-live) —— 集成 `Media3 1.3.1` + `jellyfin-media3-ffmpeg-decoder` 软解 MP2/AC-3/E-AC-3 音轨 + 广播级 **EBU R128 K-Weighting** 响度均衡（兼容 `PCM_16BIT` 与 `PCM_FLOAT`）+ 适配江苏有线遥控器物理「回看」键（`scanCode = 248`）与「收藏」键。
- **点播**：从官方 `FongMi/TV` 历史提交中定位放弃 `minSdk 21` 前的最终原版 **`v4.0.7` (`f08d0740b`)**，本地编译 32 位 `leanback-armeabi_v7a` 版，并做了 4 项定制：
  1. 适配标准 Google `Media3 1.8.0` + `NextLib FFmpeg` 软解，将 `PlayerView` 的 `app:surface_type="none"` 修复为 `surface_view`（解决播放黑屏）；
  2. 在 `VodConfig.java` / `Depot.java` 中新增**多仓（`storeHouse`）**递归展开支持；
  3. 在 `catvod/Util.java` 中让 `getIp()` 优先读取 `ra0`（修复扫码/网页推送显示内置小板 `192.168.3.101` 的问题）；
  4. 在 `HomeActivity.java` 首页复用 `TypePresenter` 增加横向分类直达栏。

---

## 六、避坑总结：能否升级 Android 8/9+？

- **不能。** 海思官方给 `Hi3798CV200` 发布的最后一个 Android SDK 止步于 **Android 7.0**（无 Project Treble / HIDL 高版本闭源 GPU 与视频硬解驱动）。
- 网上流传的所谓“海思安卓 9.0 线刷包”需高度警惕：实测常见的 `HI3798MV200` 安卓 9 固件包不仅芯片不匹配（刷入 `Hi3798CV200` 必变砖），其 `build.prop` 实为 `ro.build.version.sdk=24`（Android 7.0）伪装 `ro.build.version.release=9.0`。
- 若想改刷现代 Linux 当轻服务器/NAS，可关注 GitHub 上的 [HiSilicon-Development/Hi3798Cv200](https://github.com/HiSilicon-Development/Hi3798Cv200) 主线内核移植项目。

---

## 目录结构

```text
.
├── README.md
├── drivers/mt7601u/
│   ├── mt7601Usta.ko                  # 预编译驱动 (3.18.24_hi3798cv2x, ARMv7)
│   └── RT2870STA.example.dat          # Wi-Fi 配置模板 (WPA2-PSK AES)
├── partitions/
│   ├── hdc6910-90_emmc_partitions.xml # 银河 HDC6910-90 20 分区表
│   └── dvc-8178_emmc_partitions.xml   # 九洲 DVC-8178 21 分区表
└── scripts/
    ├── stb/
    │   ├── start_wifi_and_apps.example.sh
    │   └── debloat_packages.sh
    └── pc/
        ├── build_ram_root_boot.py     # RAM 无损 Root 引导镜像制作
        ├── backup_emmc_fast_nc.py     # 11.3 MB/s 整盘高速备份脚本
        └── gen_android5_cacerts.py    # 2026 Mozilla 根证书库打包脚本
```

---

## 七、参考资料与工具

### 论坛帖子（ZNDS 智能电视网 `HDC6910-90` 讨论）
- [江苏有线HDC6910_90大甲鱼hi3798cv200刷海美迪7系统开放root权限（ZNDS）](https://www.znds.com/forum.php?mod=viewthread&tid=1263969&extra=&highlight=hdc6910%2B90&page=1)
- [江苏有线HDC6910_90大甲鱼hi3798cv200刷海美迪7系统（ZNDS）](https://www.znds.com/forum.php?mod=viewthread&tid=1258538&highlight=hdc6910%2B90)
- [求江苏银河电子江苏有线HDC6910 90 固件包（第3页，ZNDS）](https://www.znds.com/forum.php?mod=viewthread&tid=1238804&extra=&highlight=hdc6910%2B90&page=3)

### 使用与对照过的工具 / 固件包（本仓库不托管第三方大文件）
- **海思 HiTool / HiBurn 烧录工具**（如麒麟刷机网打包版 `HiTool.exe`）：用于 `HDC6910-90` 等锁死 `Ctrl+C` 机型的串口 + 网口 eMMC 回读与烧写。
- **避坑对照包**：`海思HI3798MV200_带root权限_广电及其他三网遥控兼容_安卓9当贝纯净版线刷烧录包` —— 实测为 `Hi3798MV200` 芯片包，且 `build.prop` 实为 `ro.build.version.sdk=24`（Android 7.0）伪装 `9.0`，**严禁刷入 `Hi3798CV200`**，仅作芯片差异与分区结构对照参考。

### 相关开源项目
- [HiSilicon-Development/Hi3798Cv200](https://github.com/HiSilicon-Development/Hi3798Cv200)：Hi3798CV200 主线 64 位 Linux 6.18.y + TF-A BL31 + Debian 12/13 开源移植
- [art567/mt7601usta](https://github.com/art567/mt7601usta) · [leandrotsampa/hisilicon-kernel3](https://github.com/leandrotsampa/hisilicon-kernel3)：MT7601U 驱动源码与海思 `3.18.24` 内核参考树
- [Arrow36/lite-tv-live](https://github.com/Arrow36/lite-tv-live)：适配老旧盒子的轻量 M3U 直播播放器（FFmpeg 软解 + EBU R128 响度均衡）
- [FongMi/TV](https://github.com/FongMi/TV)：开源 TV 点播框架（`v4.0.7` / `f08d0740b` 为最后原生支持 `minSdk 21` 提交）
