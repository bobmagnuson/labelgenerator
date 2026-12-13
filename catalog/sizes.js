// The sizes offered in the grid for each part. The parts themselves (the
// categories and their types) are read from gridfinity_bin_label.scad, so a
// new part shows up by itself and falls back to its category's sizes here.
//
// Key: "Category/Type", or "Category/*" for every type of a category.
//   dias  the rows: what goes in the diameter field ("M3", "608", "10x5")
//   lens  the columns: hardware_length in mm. Parts whose label shows only the
//         diameter (nuts, washers, bearings) have no columns.
// Any other size can be typed in under the grid.

const METRIC = ["M2", "M2.5", "M3", "M4", "M5", "M6", "M8", "M10"];

export const SIZES = {
    // the ISO 4762 / ISO 7380 series up to 100 mm
    "Bolt/*":                    { dias: METRIC, lens: [4, 5, 6, 8, 10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 90, 100] },
    "Nut/*":                     { dias: [...METRIC, "M12"] },
    "Washer/*":                  { dias: [...METRIC, "M12"] },
    "Washer/Spacer":             { dias: ["M3", "M4", "M5", "M6", "M8"], lens: [1, 2, 3, 5, 8, 10] },
    "Standoff/*":                { dias: ["M2", "M2.5", "M3", "M4"], lens: [3, 5, 6, 8, 10, 12, 15, 20, 25, 30] },
    "Furniture/*":               { dias: ["5", "6", "8", "10", "12"], lens: [20, 25, 30, 35, 40, 50] },
    "Bearing/*":                 { dias: ["623", "624", "625", "626", "608", "688", "6000", "6001", "6200", "6201"] },
    "Bearing/Linear bearing":    { dias: ["LM6UU", "LM8UU", "LM10UU", "LM12UU", "LM16UU"] },
    "Magnet/*":                  { dias: ["3", "4", "5", "6", "8", "10", "12", "15", "20"], lens: [1, 1.5, 2, 3, 4, 5, 10] },
    "Magnet/Block":              { dias: ["10x5", "10x10", "20x10", "20x20", "40x10"], lens: [1, 2, 3, 5] },
    "Magnet/Ring":               { dias: ["10x3", "10x5", "12x6", "15x5", "20x10"], lens: [2, 3, 5] },
    "Magnet/Sphere":             { dias: ["3", "5", "8", "10", "12"] },
    "Other/Wall anchor":         { dias: ["5", "6", "8", "10", "12"], lens: [25, 30, 40, 50, 60] },
    "Other/Heat set insert":     { dias: ["M2", "M2.5", "M3", "M4", "M5", "M6"], lens: [3, 4, 5, 6, 8, 10] },
    // 0 is the "no length" column: the label then shows only the diameter
    "Other/Threaded rod":        { dias: ["M3", "M4", "M5", "M6", "M8", "M10", "M12"], lens: [0, 100, 250, 500, 1000] },
    "Other/Compression spring":  { dias: ["3", "4", "5", "6", "8", "10", "12"], lens: [10, 15, 20, 25, 30, 40, 50] },
    "Other/None":                { dias: METRIC, lens: [6, 8, 10, 12, 16, 20, 25, 30] },
};

export function sizesFor(category, type) {
    return SIZES[category + "/" + type] || SIZES[category + "/*"] || { dias: ["M3", "M4", "M5"], lens: [10, 20, 30] };
}
