CREATE DATABASE IF NOT EXISTS crystal_encyclopedia
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE crystal_encyclopedia;

CREATE TABLE IF NOT EXISTS stones (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    category VARCHAR(100),
    definition TEXT NOT NULL,
    origin TEXT,
    appearance TEXT,
    uses TEXT,
    traditional_meanings TEXT,
    fun_fact TEXT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO stones (id, name, category, definition, origin, appearance, uses, traditional_meanings, fun_fact) VALUES
(1, 'Clear Quartz', 'Quartz', 'Clear quartz is a common crystalline form of silicon dioxide. It is usually transparent or translucent.', 'Found in many parts of the world, including Brazil, Madagascar, the United States, and other regions.', 'Usually clear or milky white, with a glass-like shine.', 'Used in jewelry, watches, electronics, glassmaking, and as a collector''s mineral.', 'In some crystal traditions, it is associated with clarity, focus, and amplification of intentions.', 'Quartz is one of the most abundant minerals in Earth''s continental crust.'),
(2, 'Amethyst', 'Quartz', 'Amethyst is a purple variety of quartz. Its color comes mainly from trace iron and natural irradiation.', 'Important deposits occur in Brazil, Uruguay, Zambia, and other countries.', 'Ranges from pale lavender to deep violet.', 'Used in jewelry, ornaments, and mineral collections.', 'Traditionally associated with calm, balance, and protection.', 'Heating some amethyst can change its color and produce yellow or orange tones.'),
(3, 'Rose Quartz', 'Quartz', 'Rose quartz is a pink variety of quartz, commonly found in massive formations.', 'Found in places such as Brazil, Madagascar, South Africa, and the United States.', 'Usually pale to medium pink and translucent to opaque.', 'Used for beads, carvings, decorative objects, and jewelry.', 'Often associated in modern crystal traditions with love, kindness, and compassion.', 'Rose quartz is commonly carved into hearts and other decorative shapes.'),
(4, 'Citrine', 'Quartz', 'Citrine is a yellow to orange variety of quartz. Natural citrine is relatively uncommon.', 'Natural deposits are found in Brazil, Madagascar, Russia, and other locations.', 'Yellow, golden, or orange, with a glassy luster.', 'Used in rings, pendants, decorative pieces, and collections.', 'Traditionally linked with abundance, confidence, and prosperity.', 'Some commercial citrine is heat-treated amethyst.'),
(5, 'Obsidian', 'Volcanic glass', 'Obsidian is a naturally occurring volcanic glass formed when lava cools rapidly.', 'Occurs in areas with volcanic activity, including parts of the United States, Mexico, Iceland, and Japan.', 'Usually black and glassy, though other colors and patterns occur.', 'Used for ornaments, jewelry, tools, and historical cutting implements.', 'In some traditions, it is associated with grounding and protection.', 'Obsidian is not a mineral because it does not have an orderly crystal structure.'),
(6, 'Black Tourmaline', 'Tourmaline', 'A crystalline boron silicate mineral known for its dark color.', 'Brazil, Africa, and other locations', 'Usually black with a dark, glassy appearance', 'Jewelry and mineral collections', 'Associated with protection and grounding in crystal traditions.', 'Tourmaline comes in many different colors.');
