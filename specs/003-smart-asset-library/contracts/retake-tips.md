# Retake tip catalog v1

Stable ids referenced by `quality.retakeTipIds`. Text lives in `messages/{id,en}.json` under `library.tip.<ID>.title` and `library.tip.<ID>.body`; triggers and thresholds live in `services/api/config/library.yaml`. Copy below is the Bahasa source text (native, not translated), English is supplementary.

| Id | Trigger (sub-score) | Bahasa (source) | English |
|---|---|---|---|
| RT-BLUR | blur < 40 | Foto buram. Pegang HP dengan dua tangan, ketuk layar pada produk untuk fokus, lalu tahan napas saat memotret. | Blurry photo. Hold the phone with both hands, tap the product to focus and keep still. |
| RT-DARK | exposure low | Terlalu gelap. Foto ulang dekat jendela, pagi atau sore hari, tanpa lampu kilat. | Too dark. Retake near a window in the morning or afternoon, without flash. |
| RT-BRIGHT | exposure high (clipped highlights) | Terlalu terang. Geser sedikit dari sinar matahari langsung atau turunkan kecerahan di kamera. | Too bright. Move out of direct sunlight or lower the camera exposure. |
| RT-BACKLIT | exposure mixed, subject darker than background | Cahaya dari belakang produk. Putar posisi supaya cahaya jendela ada di depan atau samping produk. | Backlit. Turn so the window light falls on the front or side of the product. |
| RT-LOWRES | resolution < 40 (short side under 800 px) | Resolusi rendah. Pakai kamera utama HP, jangan tangkapan layar atau foto kiriman WhatsApp. | Low resolution. Use the main camera, not a screenshot or a photo forwarded on WhatsApp. |
| RT-CUTOFF | framing issue cut_off or cutout touches edge | Produk terpotong. Mundur sedikit supaya seluruh produk, termasuk tutup dan label, masuk bingkai. | Product cut off. Step back so the whole product, lid and label included, is in frame. |
| RT-SMALL | foreground ratio < 0.05 or framing too_small | Produk terlalu kecil. Dekatkan HP sampai produk mengisi sekitar dua pertiga foto. | Product too small. Move closer until it fills about two thirds of the photo. |
| RT-CLUTTER | framing issue cluttered | Latar terlalu ramai. Pakai alas polos seperti kertas putih atau kain, singkirkan barang lain. | Busy background. Use a plain surface such as white paper or cloth and clear other items. |
| RT-TILT | framing issue tilted | Foto miring. Aktifkan garis bantu kamera dan sejajarkan dengan meja. | Tilted. Turn on the camera grid and level it with the table. |
| RT-GLARE | framing issue glare | Ada pantulan cahaya di kemasan. Miringkan produk sedikit atau pindahkan sumber cahaya. | Glare on the packaging. Tilt the product slightly or move the light source. |
| RT-TEXT | hasText and ocr unreadable (framing text_unreadable) | Tulisan label kurang terbaca. Foto lebih dekat dan tegak lurus ke label. | Label text hard to read. Shoot closer and straight at the label. |
