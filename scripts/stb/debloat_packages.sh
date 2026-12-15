#!/system/bin/sh
# Reversible debloat script for Jiangsu Cable Hi3798CV200 STBs (HDC6910-90 / DVC-8178)
# Keeps:
# - com.ipanel.join.jiangsu.setting (system settings)
# - com.ipanel.ime & com.ipanel.apps.volumnpanel (IR remote / volume / IME)
# - tvsserver & camanagerserver in init.bigfish.sh (required by JiangSuSetting)

settings put secure install_non_market_apps 1
settings put secure immersive_mode_confirmations confirmed
settings put global window_animation_scale 0.5
settings put global transition_animation_scale 0.5
settings put global animator_duration_scale 0.5

for pkg in \
  com.ipanel.upgrade \
  com.ipanel.join.jiangsu.infocollect \
  com.ipanel.apps.loading \
  com.huan.suzhouappstore \
  com.rojao.rojaoiadv \
  tv.huan.tencentTV \
  com.gitvvideo.jiangsuyouxian \
  com.bestv.iptv.tv \
  com.cibn.tv \
  com.cbn.ibcp.tvchangdiandian \
  es.com.jscnzntj.tv \
  com.ipanel.join.home.js \
  com.ipanel.join.live.js \
  cn.ipanel.tvapps.jiangsu.camodules \
  com.ipanel.tvapps.tsvodsourceservice \
  com.ccdt.app.tv.tvspeech \
  com.coocaa.push.jscn \
  com.ipanel.join.ebmservice \
  com.ipanel.apps.tm_sz
do
  pm list packages | grep -q "^package:${pkg}$" && pm disable "$pkg"
done
