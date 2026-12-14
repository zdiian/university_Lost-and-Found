package com.fast.system.service;

import javax.imageio.ImageIO;
import javax.imageio.stream.MemoryCacheImageInputStream;
import javax.imageio.stream.MemoryCacheImageOutputStream;
import java.awt.Color;
import java.awt.RenderingHints;
import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;

/** 只缩小送检副本，原文件在校验通过后按原有方式保存。 */
final class WxImagePreview {
    static final int MAX_BYTES = 950_000;

    private WxImagePreview() {}

    static byte[] jpeg(byte[] bytes) throws IOException {
        BufferedImage source = decode(bytes);
        double scale = Math.min(0.9, 1600.0 / Math.max(source.getWidth(), source.getHeight()));
        while (true) {
            int width = Math.max(1, (int) (source.getWidth() * scale));
            int height = Math.max(1, (int) (source.getHeight() * scale));
            BufferedImage image = new BufferedImage(width, height, BufferedImage.TYPE_INT_RGB);
            var graphics = image.createGraphics();
            try {
                graphics.setRenderingHint(RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_BILINEAR);
                graphics.drawImage(source, 0, 0, width, height, Color.WHITE, null);
            } finally {
                graphics.dispose();
            }
            var output = new ByteArrayOutputStream();
            try (var stream = new MemoryCacheImageOutputStream(output)) {
                if (!ImageIO.write(image, "jpeg", stream)) throw new IOException();
            }
            if (output.size() <= MAX_BYTES) return output.toByteArray();
            if (width == 1 && height == 1) throw new IOException();
            scale *= 0.75;
        }
    }

    private static BufferedImage decode(byte[] bytes) throws IOException {
        try (var input = new MemoryCacheImageInputStream(new ByteArrayInputStream(bytes))) {
            var readers = ImageIO.getImageReaders(input);
            if (!readers.hasNext()) throw new IOException();
            var reader = readers.next();
            try {
                reader.setInput(input, true, true);
                // 解码时先降采样，避免直接分配超大像素矩阵。
                int longest = Math.max(reader.getWidth(0), reader.getHeight(0));
                int step = Math.max(1, Math.ceilDiv(longest, 3200));
                var params = reader.getDefaultReadParam();
                params.setSourceSubsampling(step, step, 0, 0);
                return reader.read(0, params);
            } finally {
                reader.dispose();
            }
        }
    }
}
