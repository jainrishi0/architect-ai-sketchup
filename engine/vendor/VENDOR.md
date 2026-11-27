# Vendored archcad snapshot (read-only)

Do not edit. Refresh with `python tools/import_cad_automation.py`.

- Source: `C:\Users\RISHI JAIN\Documents\Codex\architectural-cad-bim-automation`
- Source commit: `1518477e98c14236e1959a66d637bf72129a8dd4` plus uncommitted changes as of 2026-11-27 14:02
- Files: 166 (13 uncommitted in source, marked `*`)
- Import: put `engine/vendor` on `sys.path`, then `import archcad` (zero third-party dependencies, Python 3.12).
- Private files stay on the owner's drive and are found by path (see docs/CAD_AUTOMATION_IMPORT.md).

| sha256 | file |
|---|---|
| 70ecffa21fcbc9d8 | archcad/__init__.py |
| 935a1c1166b0c1ea | archcad/__main__.py |
| f4b9d55b8ded0c97 | archcad/adapters/__init__.py |
| 819ec56e8554f3b3 | archcad/adapters/autocad/__init__.py |
| 4da87d05f1bda8a3 | archcad/adapters/bim/__init__.py |
| b4116dc1b4ba2c7b | archcad/adapters/yqarch/__init__.py |
| 9c6b4e87a1cc1dfc | archcad/boq.py |
| 7e70071b5c45546b | archcad/building.py |
| a1a8be0da886065b | archcad/cadlib.py |
| 1c3f85195dc150a9 | archcad/ceiling_design.py * |
| a23b050f9e699e52 | archcad/ceiling_details.py * |
| 78448ff165e638e8 | archcad/city_rules.py |
| ad97b883e98cc552 | archcad/cli.py |
| 94e7ebdf36b4bb8b | archcad/commercial.py |
| c56f02345d202002 | archcad/constraints.py |
| 2ed055e7eaa6cd97 | archcad/data/block_catalog.json |
| bef630b6d9ee717e | archcad/data/city_rules.json |
| 21514fb2a17b8949 | archcad/data/rules.json |
| 4729d2906762fa67 | archcad/data/standards.json |
| 2ec298f814e43dc0 | archcad/describe.py |
| 3e188faabb4781a4 | archcad/design_check.py |
| b28f87a7c5f0caa7 | archcad/drawing.py * |
| 5fe42a6c84d01c51 | archcad/dxf.py |
| 232bfe51497ace47 | archcad/feature_walls.py * |
| ae3255c29c63d747 | archcad/fire.py |
| 073b13dd1988baf7 | archcad/hub.py |
| c28e3a8c57a4310d | archcad/ifc_export.py |
| c2d8d886911f2456 | archcad/intake.py |
| 9223621fbb75193a | archcad/interiors.py * |
| 7d136357d64347a1 | archcad/joinery.py |
| 5d6ee8542989c865 | archcad/layout.py |
| 57ddf78b30e47c73 | archcad/mep.py |
| a5ed32d908ac6bac | archcad/model.py |
| f4430a8e3f7e21be | archcad/native.py |
| 3441028e06b78cb0 | archcad/orchestrator.py |
| ff83972e413e3b1a | archcad/parametric.py |
| 1304c9b00ac90ef5 | archcad/plot.py |
| 7425930fd2ddffcf | archcad/plotcheck.py |
| 0271a2a8b7f18507 | archcad/rules.py |
| a4d1352571169a3c | archcad/run.py |
| 6565c869945a5387 | archcad/services.py |
| d88091a519f03ecf | archcad/stairs.py |
| d140feb08e1bc279 | archcad/structure.py |
| 1e4ad4260aab22fe | archcad/symbols.py * |
| a3c1f1ad736a9f01 | archcad/validation.py |
| c2af5c9776aa2762 | archcad/vastu.py |
| a1ff953292a19d36 | archcad/wardrobe_kit.py * |
| da5d897423d241e4 | archcad/windows.py |
| 3a950eeac62564eb | archcad_extras/scripts/autocad/ingest_blocks.ps1 |
| 7e8db812447de8e9 | archcad_extras/scripts/block_sheet.py |
| 2622e47bc1c3fe22 | archcad_extras/scripts/ceiling_16x15.py |
| 7d2ea9d29b73e8c6 | archcad_extras/scripts/export_autocad_dwg.ps1 |
| 149abac1624c28cb | archcad_extras/scripts/install_ifc.ps1 |
| 0c46a1cf56b781b0 | archcad_extras/scripts/plan_audit.py |
| 35e4ccf40dd91685 | archcad_extras/scripts/verify_plot_autocad.ps1 |
| da4cbfc5685df39d | archcad_extras/scripts/wardrobe_kit_demo.py * |
| d220cffa66cab202 | archcad_extras/scripts/yqarch_probe.ps1 |
| 982509879a321f2f | archcad_extras/tests/test_autocad_adapter.py |
| 3c8e8f5f38123712 | archcad_extras/tests/test_bim_adapter.py |
| d3b6acc8f0ca8eef | archcad_extras/tests/test_building.py |
| 271f66510f07d0ef | archcad_extras/tests/test_cadlib.py |
| d3c0a99ba969d653 | archcad_extras/tests/test_ceiling_design.py * |
| 349c3e5ed6e8ca78 | archcad_extras/tests/test_city_rules.py |
| 2faf0be83bb9d3f0 | archcad_extras/tests/test_commercial.py |
| 02f4b9f8396ff2e5 | archcad_extras/tests/test_constraints.py |
| 88c49b9a86a2f89f | archcad_extras/tests/test_describe.py |
| d02c62bfba7cadd6 | archcad_extras/tests/test_design_check.py |
| 265d1f18b3e962b9 | archcad_extras/tests/test_drawing.py |
| 6d971e0ee686c052 | archcad_extras/tests/test_dxf.py |
| f6477a2cc571ca52 | archcad_extras/tests/test_fire_boq_lighting.py |
| 28aa55bf3e1ef276 | archcad_extras/tests/test_fit_text.py * |
| 5f97f73f4f9f8669 | archcad_extras/tests/test_gaps.py |
| 2e836cb9d091c95e | archcad_extras/tests/test_ifc.py |
| cf2cbcd37c8594ad | archcad_extras/tests/test_intake.py |
| 36526463029c4bac | archcad_extras/tests/test_interiors.py * |
| bad051ee99cb52f1 | archcad_extras/tests/test_joinery.py |
| e46690890c3715d1 | archcad_extras/tests/test_layout.py |
| 312af16045b5914f | archcad_extras/tests/test_mep.py |
| 1018a258cd11422b | archcad_extras/tests/test_model.py |
| fb9dffde70999cfe | archcad_extras/tests/test_multistorey.py |
| 4b4de03569ffd3b8 | archcad_extras/tests/test_native.py |
| cae426cf02edefb1 | archcad_extras/tests/test_orchestrator.py |
| ff52ba9ba28b2cee | archcad_extras/tests/test_parametric.py |
| f14ae810c2a222d2 | archcad_extras/tests/test_plotcheck.py |
| 740212fd49e79ec5 | archcad_extras/tests/test_review_lessons.py |
| 78266c2d216c5b4c | archcad_extras/tests/test_rules.py |
| 7298d30d6a604f38 | archcad_extras/tests/test_run.py |
| 092e959bd4851b5f | archcad_extras/tests/test_structure_services.py |
| addfc019f8a1a3df | archcad_extras/tests/test_symbols.py |
| 7bd8a7db0fff95b4 | archcad_extras/tests/test_typologies_layers.py |
| bcb2aef5f4d86439 | archcad_extras/tests/test_validation.py |
| 95b03260d2c8c3dc | archcad_extras/tests/test_vastu.py |
| be3f75d48ca0ef88 | archcad_extras/tests/test_wardrobe_kit.py * |
| 889eaf9f22c3c3ed | archcad_extras/tests/test_windows.py |
| 0c8214b91a877a9c | archcad_extras/tests/test_yqarch_adapter.py |
| d15d4ea463f724c6 | archcad_extras/benchmark/brief-3bhk-vastu.json |
| 0697b7af08ae0a86 | archcad_extras/benchmark/brief-3bhk.json |
| 14fda2902c049921 | archcad_extras/benchmark/brief-duplex.json |
| 3078df1de5c51e3f | archcad_extras/benchmark/two-bedroom-apartment/apartment.json |
| e0a7d2e343136b33 | archcad_extras/tools/build_rules.py |
| aa1175ed73f02c77 | archcad_extras/tools/sync_knowledge.py |
| 4a924a36de9c2cfc | archcad_extras/projects/sidca-2027/boards.py |
| d16975f8627c6088 | archcad_extras/projects/sidca-2027/concept.py |
| 6dc56c414ca2bf36 | archcad_extras/projects/sidca-2027/details.py |
| d09b61ea49de3f4b | archcad_extras/projects/sidca-2027/details_bar.py |
| 7d67aa13ed83e7c4 | archcad_extras/projects/sidca-2027/details_bed.py |
| a2a3baee47accb9d | archcad_extras/projects/sidca-2027/details_kit.py |
| 4d04dba024693acf | archcad_extras/projects/sidca-2027/layout.py |
| bfc8b1ab319d8e54 | archcad_extras/projects/sidca-2027/rcp.py |
| 5aef925a222c02b4 | archcad_extras/projects/sidca-2027/rcp_backup_v1.txt * |
| 9bbd2f0a2eaad6fd | archcad_extras/projects/sidca-2027/render3d.py |
| 3b94c6eeb5bc5ee8 | archcad_extras/projects/sidca-2027/sections.py |
| ca589bc3e7b8fe5b | archcad_extras/projects/sidca-2027/shell3d/build_ops.py |
| ebfb46ab1c561583 | archcad_extras/projects/sidca-2027/shell3d/make_plan.py |
| dc4c6d9c1eee833c | archcad_extras/projects/sidca-2027/shell3d/shell_ops.py |
| 6b0d905fe7dcdb9a | archcad_extras/projects/sidca-2027/shell3d/verify_shell.py |
| 28ef5c926c9778db | archcad_extras/projects/sidca-2027/shell3d/walls_sidca.py |
| adefb7136e24032f | archcad_extras/projects/sidca-2027/social_options.py |
| 04ef937617a0b04b | archcad_extras/projects/sidca-2027/spec.py |
| 998a3178e63f4ed4 | archcad_extras/projects/sidca-2027/titleblock.py |
| 54dba3b1319ac943 | archcad_extras/projects/sidca-2027/wic_options.py |
| f30f17a1f45e2d51 | archcad_extras/projects/the-other-side/00_PROJECT_AUDIT/audit_environment.py |
| 38e4242abc3e2c12 | archcad_extras/projects/the-other-side/00_PROJECT_AUDIT/environment-audit.json |
| 6cb867526b971e0f | archcad_extras/projects/the-other-side/00_PROJECT_AUDIT/ENVIRONMENT-AUDIT.md |
| b0c5feae547636af | archcad_extras/projects/the-other-side/02_SITE_SURVEY/site_plan.py |
| 26edefddf06f9718 | archcad_extras/projects/the-other-side/03_DESIGN_CONCEPT/concept-evaluation.json |
| cc3eeb40cffca791 | archcad_extras/projects/the-other-side/03_DESIGN_CONCEPT/CONCEPT-EVALUATION.md |
| 36ee2f7be23087ef | archcad_extras/projects/the-other-side/03_DESIGN_CONCEPT/concepts.py |
| f0687f930a3ee763 | archcad_extras/projects/the-other-side/04_SPACE_PROGRAM/program.json |
| ec7cb8f155e53689 | archcad_extras/projects/the-other-side/04_SPACE_PROGRAM/program.py |
| 121b1161fdf8bc06 | archcad_extras/projects/the-other-side/05_CAD_STANDARDS/build_library.py |
| f8a9d42a70d4c92f | archcad_extras/projects/the-other-side/05_CAD_STANDARDS/build_standards.py |
| 09a8e772e761fc92 | archcad_extras/projects/the-other-side/05_CAD_STANDARDS/cad_standards.json |
| 4ed481fc0331964f | archcad_extras/projects/the-other-side/05_CAD_STANDARDS/ergonomic_library.json |
| 4e7dc65c8a099863 | archcad_extras/projects/the-other-side/06_PARAMETRIC_MODEL/GEOMETRY-ARCHITECTURE.md |
| f16ab48b5dfc970d | archcad_extras/projects/the-other-side/06_PARAMETRIC_MODEL/model-P01-C2.json |
| f9ca9894648e2dd9 | archcad_extras/projects/the-other-side/06_PARAMETRIC_MODEL/model.json |
| 431999af761879e1 | archcad_extras/projects/the-other-side/06_PARAMETRIC_MODEL/standards-sample-model.json |
| 3418a7e7ee55197b | archcad_extras/projects/the-other-side/07_FLOOR_PLANS/master.py |
| ae7942ca8176d327 | archcad_extras/projects/the-other-side/07_FLOOR_PLANS/master_c4.py |
| 7f94d7a5f8518edd | archcad_extras/projects/the-other-side/08_KITCHEN_AND_BAR/equipment-schedule.json |
| 0adaf96372f551d4 | archcad_extras/projects/the-other-side/08_KITCHEN_AND_BAR/kitchen_bar.py |
| f622914213b3ce04 | archcad_extras/projects/the-other-side/19_SCHEDULES/seating-schedule.json |
| 479d202eb3251f9a | archcad_extras/projects/the-other-side/19_SCHEDULES/seating.py |
| e95642d6af6dfceb | archcad_extras/projects/the-other-side/23_QA_REPORTS/publish-log.json |
| 2257fb69749fc8f4 | archcad_extras/projects/the-other-side/PROGRESS.md |
| 2363c6e053c7183f | archcad_extras/projects/the-other-side/project.json |
| 868a5c9ad6d9214d | archcad_extras/projects/the-other-side/tests/test_fixes.py |
| 74e5c04378c27cff | archcad_extras/projects/the-other-side/tests/test_stage02.py |
| 72f125d5ff44079d | archcad_extras/projects/the-other-side/tests/test_stage03_05.py |
| 95abce2efac04648 | archcad_extras/projects/the-other-side/tests/test_stage06.py |
| 5a3fefca4bd3fa5f | archcad_extras/projects/the-other-side/tests/test_stage07.py |
| b6813537cffc0f7c | archcad_extras/projects/the-other-side/tests/test_stage07_c4.py |
| 170dd753edbf5568 | archcad_extras/projects/the-other-side/tests/test_stage08.py |
| ef7a96f6d0994ef9 | archcad_extras/projects/the-other-side/tests/test_stage09.py |
| 67d93160c2042f84 | archcad_extras/projects/the-other-side/tos/__init__.py |
| a1c43007eaff42af | archcad_extras/projects/the-other-side/tos/acad.py |
| 5aa2dc35bf201f7e | archcad_extras/projects/the-other-side/tos/arcfit.py |
| b39cc621f34a7edb | archcad_extras/projects/the-other-side/tos/blocks.py |
| 25eb1ed79f4e4ab4 | archcad_extras/projects/the-other-side/tos/cad.py |
| 78d14bd39af7b1f0 | archcad_extras/projects/the-other-side/tos/concept.py |
| 800e9830f52d91f4 | archcad_extras/projects/the-other-side/tos/config.py |
| 69090d879b9b96a9 | archcad_extras/projects/the-other-side/tos/geom.py |
| a015483c9b9b45af | archcad_extras/projects/the-other-side/tos/publish.py |
| 7a24042534280861 | archcad_extras/pyproject.toml |
| 9692658efda1cd7a | archcad_extras/config.example.json |
