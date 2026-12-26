// Copyright (c) 2026, HKSoHo and contributors
// For license information, please see license.txt

const PACKING_SETS = [
	{ suffix: "", min: 1 },
	{ suffix: "_2", min: 2 },
	{ suffix: "_3", min: 3 },
];

frappe.ui.form.on("Article Master", {
	refresh(frm) {
		if (!frm.doc.number_of_separate_packing) {
			frm.set_value("number_of_separate_packing", "1");
		}
	},
	number_of_separate_packing(frm) {
		recalc_all_packing(frm);
	},
});

PACKING_SETS.forEach(({ suffix }) => {
	["inner", "middle", "outer"].forEach((box) => {
		["lenght", "width", "height"].forEach((dim) => {
			frappe.ui.form.on("Article Master", {
				[`${dim}_${box}_box_cm${suffix}`](frm) {
					recalc_packing_set(frm, suffix);
				},
			});
		});
	});
	frappe.ui.form.on("Article Master", {
		[`pcsctn${suffix}`](frm) {
			recalc_qty20(frm, suffix);
		},
		[`volumn_outer_box_m3${suffix}`](frm) {
			recalc_qty20(frm, suffix);
		},
	});
});

function packing_count(frm) {
	const count = cint(frm.doc.number_of_separate_packing) || 1;
	return Math.min(Math.max(count, 1), 3);
}

function recalc_all_packing(frm) {
	const count = packing_count(frm);
	PACKING_SETS.forEach(({ suffix, min }) => {
		if (count >= min) {
			recalc_packing_set(frm, suffix);
		}
	});
}

function recalc_packing_set(frm, suffix) {
	["inner", "middle", "outer"].forEach((box) => recalc_box_volume(frm, suffix, box));
	recalc_qty20(frm, suffix);
}

function recalc_box_volume(frm, suffix, box) {
	const length = flt(frm.doc[`lenght_${box}_box_cm${suffix}`]);
	const width = flt(frm.doc[`width_${box}_box_cm${suffix}`]);
	const height = flt(frm.doc[`height_${box}_box_cm${suffix}`]);
	const volume = length && width && height ? (length * width * height) / 1000000 : 0;
	const fieldname = `volumn_${box}_box_m3${suffix}`;
	if (flt(frm.doc[fieldname]) !== flt(volume)) {
		frm.set_value(fieldname, volume);
	}
}

function recalc_qty20(frm, suffix) {
	const volume = flt(frm.doc[`volumn_outer_box_m3${suffix}`]);
	const pcs = cint(frm.doc[`pcsctn${suffix}`]);
	const value = volume > 0 && pcs ? Math.round((28 / volume) * pcs) : 0;
	const fieldname = `qty20${suffix}`;
	if (cint(frm.doc[fieldname]) !== value) {
		frm.set_value(fieldname, value);
	}
}
