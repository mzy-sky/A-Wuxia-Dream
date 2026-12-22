# art_src/blender — 丹炉低模与渲染

- `cauldron_scene.py` — Blender 5.3 场景：32 段车削炉身、卷沿、双立耳、三足+蹄趾、弦纹/乳钉、
  纹饰贴图 UV、熔岩池、悬浮金丹、五点灯光、正交相机，EEVEE 840×720 RGBA 渲染。
- `make_cauldron_texture.py` — 用 Pillow 画 1024×512 纹饰贴图（回纹 / 饕餮 / 夔龙卷 / 垂叶纹）。
- `cauldron_body_tex.png` — 纹饰贴图产物。
- `cauldron_render.png` — 840×720 原始渲染，供 `tools/art_items.py` 的 `build_cauldron_post` 像素化。
- `cauldron_render.png` 同内容另存 `docs/big_cauldron_render_raw.png` 作为参考预览。

复现：在工程根目录运行 `python tools/art_items.py all`（纹饰 → Blender → 像素化 → 联系表），
或单独运行本条：

```powershell
python tools/art_items.py cauldron-texture
& $BLENDER -b --factory-startup -P art_src/blender/cauldron_scene.py
# $BLENDER 为 Blender 5.x 可执行文件路径（也可直接运行 python tools/art_items.py all，由脚本解析 BLENDER / --blender）
python tools/art_items.py cauldron-post
```

注意：Blender 自带的 Python 没有 Pillow，所以纹饰贴图先由外层 Pillow 脚本生成，Blender 只读取 PNG。
`cauldron_scene.py` 启动时如果找不到 `cauldron_body_tex.png` 会以无纹饰白模渲染（缺图容错）。
