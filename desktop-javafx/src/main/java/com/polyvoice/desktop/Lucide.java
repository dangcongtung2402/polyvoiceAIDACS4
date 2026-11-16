package com.polyvoice.desktop;

import javafx.scene.text.Font;
import javafx.scene.text.Text;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Objects;
import java.util.Properties;

final class Lucide {
    private static final Properties GLYPHS = loadGlyphs();
    private static final Font FONT = Objects.requireNonNull(Font.loadFont(
            Lucide.class.getResource("icons/lucide.ttf").toExternalForm(), 16));

    private Lucide() { }

    static Text icon(String name, double size) {
        String codepoint = GLYPHS.getProperty(name);
        if (codepoint == null) {
            throw new IllegalArgumentException("Unknown Lucide icon: " + name);
        }
        Text icon = new Text(Character.toString(Integer.parseInt(codepoint)));
        icon.setFont(Font.font(FONT.getFamily(), size));
        icon.getStyleClass().add("lucide");
        icon.setMouseTransparent(true);
        return icon;
    }

    private static Properties loadGlyphs() {
        Properties glyphs = new Properties();
        try (InputStream input = Lucide.class.getResourceAsStream("icons/codepoints.properties")) {
            glyphs.load(Objects.requireNonNull(input));
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
        return glyphs;
    }
}
