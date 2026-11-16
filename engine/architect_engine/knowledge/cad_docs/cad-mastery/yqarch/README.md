# YQArch command reference (read-only inventory)

Source: `C:\yqarch\YQArch\sys\shortcut_6.7.4c.yqs`, YQArch's own command and shortcut list, parsed read-only on 2026-11-09. Nothing was loaded or run, and the install was not modified. Machine-readable copy: [yqarch-commands.json](yqarch-commands.json).

**Status: tested on 2026-11-09 (results below); the rest listed only.** YQArch 6.7.4c documents support up to AutoCAD 2024; this machine runs AutoCAD 2025. Its commands are interactive AutoLISP (`yqarch.vlx`) prompts, so syntax and parameters can only be confirmed by running them in a copied profile on a disposable drawing. That test needs your approval because YQArch was to stay untouched.

**477 commands in 22 categories.**

## System Setup (16)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQARCH` | `YQ` | YQArch Command Pandect | 源泉总览命令 |
| `YQ_SYS_SETTING` | `YQSYS` | User Preferences | 用户系统配置 |
| `YQ_TOOLBARSON` | `TBA` | Show YQ Toolbars | 打开图形按钮 |
| `YQ_TOOLBARSOFF` | `TBAF` | Hide YQ Toolbars | 关闭图形按钮 |
| `YQ_SETUSER` | `YQUSER` | Select Current User | 选择当前用户 |
| `YQ_LANG` | `YQLANG` | Select Language | 切换提示语言 |
| `YQ_SETUNITS` | `YQUNITS` | Set Default Units | 设定绘图单位 |
| `YQ_MENU` | `YQMENU` | Reload YQArch Menu | 加载源泉菜单 |
| `YQ_SETDWGSCALE` | `SD` | Set Drawing Scale | 设置图纸/符号比例 |
| `YQ_DWGFRAME` | `TK` | Drawing Frame | 绘制图框 |
| `YQ_HELP` | `YQHELP` | YQArch Help | 详细帮助文档 |
| `YQ_VER` | `YQVER` | YQArch Version | 源泉设计版本 |
| `YQ_WEBSITE` | `YQWEB` | YQArch Website | 下载更新网站 |
| `YQ_ABOUT` | `YQABOUT` | About YQArch | 关于源泉设计 |
| `YQ_DONATE` | `YQJZ` | Donate & Support | 赞助与支持 |
| `YQ_UNINSTALL` | `YQUNINST` | YQArch Uninstall | 卸载源泉设计 |

## Plane Wall/Column (18)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_AXISLINE` | `AX` | Draw Axis Line | 画轴线 |
| `YQ_GRIDAXIS` | `ZXW` | Draw Grid Axis | 简单轴线网 |
| `YQ_WALL` | `WW` | Draw Wall | 画墙 |
| `YQ_TRIM_FIX_WALL` | `TW` | Wall Scissor | 智能墙剪 |
| `YQ_WALL_CHGTHK` | `WWT` | Change Wall Thickness | 修正墙体厚度 |
| `YQ_LINE2WALL` | `XWW` | Lines to Walls | 轴线变墙 |
| `YQ_WALL_CDOFFSET` | `WWO` | Wall Offseting | 墙净距偏移 |
| `YQ_WALL2AXIS` | `WWA` | Rebuilt Wall Axis | 求墙中轴线 |
| `YQ_FILL_WALL` | `WWF` | Fill in Walls/Columns | 填充墙、柱 |
| `YQ_R_COLUMN` | `ZZR` | Rectangular Column | 画方柱子 |
| `YQ_O_COLUMN` | `ZZC` | O Shape Column | 画圆柱子 |
| `YQ_L_COLUMN` | `ZZL` | L Shape Column | 画L型柱子 |
| `YQ_T_COLUMN` | `ZZT` | T Shape Column | 画T型柱子 |
| `YQ_C_COLUMN` | `ZZX` | + Shape Column | 画十字型柱子 |
| `YQ_AXIS_COLUMN` | `ZZBZ` | Arrange Columns | 轴线布置柱子 |
| `YQ_PLINE2COLUMN` | `XXZZ` | Convert to Column | 变成柱子 |
| `YQ_FILL_COLUMN` | `ZZF` | Fill in Columns | 填充柱子 |
| `YQ_ERASE_WALL` | `EW` | Del Win/Dr/Wall/Col | 删除墙柱门窗 |

## Plane Window/Door (24)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_HOLE_DOOR` | `AD` | Open Door | 墙或轴线开普通门 |
| `YQ_DOOR` | `AD2` | Draw a Door | 两点画普通门 |
| `YQ_HOLE_WIN` | `AW` | Open Window | 墙或轴线开普通窗 |
| `YQ_WIN` | `AW2` | Draw a Window | 两点画普通窗 |
| `YQ_WINDOOR_REPLACE` | `TD` | Replace Window/Door | 普通门窗置换 |
| `YQ_HOLE` | `HO` | Auto Open Hole | 墙上开门洞 |
| `YQ_HOLE_POCKETDOOR` | `ADT` | Open Pocket Door | 墙或轴线开门套门 |
| `YQ_POCKETDOOR` | `ADT2` | Draw a Pocket Door | 两点画门套门 |
| `YQ_POCKETDOOR_REPLACE` | `TDD` | Replace by Pocket Door | 替代为门套门 |
| `YQ_HOLE_WINDOW` | `WD` | Open Param Window | 墙或轴线开参数窗 |
| `YQ_WINDOW` | `WD2` | Draw a Param Window | 两点画参数窗 |
| `YQ_WINDOW_REPLACE` | `TDW` | Replace by Param Window | 替代为参数窗 |
| `YQ_HOLE_CORNERWINDOW` | `WDZ` | Open Corner Window | 墙上开转角窗 |
| `YQ_CWINDOW_REPLACE` | `TDZ` | Replace Corner Window | 转角窗替换样式 |
| `YQ_DOORSILL` | `MKX` | Doorsill Manager | 门槛线管理 |
| `YQ_DOOROPENING` | `MDX` | Door Opening Manager | 门洞线管理 |
| `YQ_LINE2WINDOW` | `XWD` | Lines to Windows | 线变平面窗 |
| `YQ_WIDTH_WINDOOR` | `CW` | Change Window/Door Width | 修改门窗宽度 |
| `YQ_MOVE_WINDOOR` | `VW` | Move Window/Door | 左右移动门窗 |
| `YQ_REPAIR` | `XF` | Repair Win/Door/Column | 修正门窗及柱子 |
| `YQ_MOVEANDFIX` | `VX` | Move and Fix | 移动并修正 |
| `YQ_COPYANDFIX` | `CX` | Copy and Fix | 复制并修正 |
| `YQ_MIRRORANDFIX` | `RRX` | Mirror and Fix | 镜像并修正 |
| `YQ_WINSERIALNUMBER` | `WBH` | Window Serial Number | 门窗编号管理 |

## Building Components (21)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_SLDCOMPONENTS` | `GJ` | Index of Arch Components | 建筑构件集 |
| `YQ_ESCALATOR` | `LTF` | Plan/Elev Escalator | 自动扶梯平面立面 |
| `YQ_STAIRCASE_PLAN` | `LTJ` | Plan of Staircase | 矩形楼梯间平面 |
| `YQ_ARCSTAIR_PLAN` | `LTA` | Plan of Arc Staircase | 弧形楼梯平面 |
| `YQ_LIFT_PLAN` | `DTJ` | Plan of Elevator | 电梯轿厢平面 |
| `YQ_DOOR_ELEVATION` | `ADE` | Elevation of Door | 平开门立面 |
| `YQ_DOOR_SECTION` | `ADS` | Section of Door | 平开门剖面 |
| `YQ_BAYWIN_SECTION` | `WTS` | Section of Bay Window | 绘制凸窗剖面 |
| `YQ_WINDOW_ELEVATION` | `WDE` | Elevation of Window | 窗户立面 |
| `YQ_WINDOW_SECTION` | `WDS` | Section of Window | 窗户剖面 |
| `YQ_SHUTTER` | `BY` | Elev/Sect of Shutter | 百叶立剖窗 |
| `YQ_CURTAINGLASS` | `MBL` | Curtain Wall Glass | 幕墙玻璃剖面 |
| `YQ_LINES2WINELEV` | `WDD` | Lines to WIN Elevation | 线框变窗户立面 |
| `YQ_SN2WINELEV` | `T2W` | WINDOW/DOOR SN. to Elev. | 门窗编号变立面框 |
| `YQ_CURTAINWALL` | `MQ` | Elevation Curtain Wall | 幕墙立面 |
| `YQ_GLASS_PARTITION` | `MQS` | Section of Partition" | 绘制幕/隔墙剖面 |
| `YQ_BANISTER` | `LG` | Elevation Banister | 扶手栏杆立面 |
| `YQ_STAIRCASE_SECTION` | `LTP` | Section of Staircase | 楼梯间剖面 |
| `YQ_STEP_SECTION` | `LXTB` | Section of Steps | 拉线踏步 |
| `YQ_WATERPROOF` | `FSC` | Section of Waterproof | 绘制防水层剖面 |
| `YQ_STUCCO` | `FN` | Section of Stucco | 绘制粉刷层剖面 |

## Decoration Components (30)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_SLDDECORATION` | `ZS` | Index of Deco Components | 装饰构件集 |
| `YQ_AUTOFURNITURE` | `JJ` | Auto Arrange Furniture | 家具洁具布置 |
| `YQ_ARRANGEWC` | `WC` | Arrange WC/shower room | 厕所浴室布置 |
| `YQ_CHESTPLAN` | `YG` | Plan of Chest | 衣柜平面 |
| `YQ_CURTAINPLAN` | `CLP` | Plan of Curtain | 窗帘平面 |
| `YQ_PLASTERSTRINGPLAN` | `SGX` | Plan of Plaster String | 石膏线平面 |
| `YQ_CUPBOARDPLAN` | `GZ` | Plan of Cupboard | 简易柜子平面 |
| `YQ_CUPBOARDELEV` | `GZE` | Elev. of Cupboard | 简易柜子立面 |
| `YQ_STONETILE` | `STB` | Section of Stone Tile | 石材板剖面 |
| `YQ_WOODENFRAME` | `MF` | Section of Wooden Frame | 木方架子剖面 |
| `YQ_ARRAY_BOARDS` | `CBZ` | Boards Array | 层板阵列 |
| `YQ_BLOCKBOARD` | `MGB` | Section of Blockboard | 木工板剖面 |
| `YQ_PLYWOOD` | `JB` | Section of Plywood | 夹板剖面 |
| `YQ_WOODFLOORING` | `MDB` | Section of Wood Flooring | 木地板面 |
| `YQ_GYPSUMBOARD` | `SGB` | Section of Gypsum Board | 石膏板剖面 |
| `YQ_LIGHTTROUGH` | `THDC` | Section Light Trough | 暗藏灯槽剖面 |
| `YQ_PARTITIONWALL` | `GQ` | Partition Wall | 轻钢龙骨隔墙 |
| `YQ_GLASS` | `BL` | Section of Glass | 玻璃剖面 |
| `YQ_FORMEDSTEEL` | `XG` | Formed Steel | 型钢截面 |
| `YQ_IRONFRAME` | `JGJ` | Section Iron frame | 角钢架子剖面 |
| `YQ_INSULATION` | `BWM` | Cotton Insulation | 保温棉剖面 |
| `YQ_WELDINGLINE` | `HF` | Welding Line | 绘制焊缝 |
| `YQ_HOSE` | `RG` | Draw Hose | 绘制软管 |
| `YQ_PIPE` | `GX` | Draw Pipe | 绘制管线 |
| `YQ_BOARDHOLE` | `KD` | Hole on Board | 板上方孔洞 |
| `YQ_CYLINDERSHADOW` | `YZX` | Cylinder shadow | 圆柱影线 |
| `YQ_BACKBOLTHOLE` | `BSK` | Back-Bolt Hole | 画背栓孔 |
| `YQ_AUTOLAMPS` | `DJ` | Arrange Lamps | 平面灯具布置 |
| `YQ_RANDOMSPREAD` | `MTX` | Random Spread | 满天星铺满 |
| `YQ_INDOORELEV` | `LM` | Indoor Elevation | 生成室内立面框架 |

## Architectural Symbols (17)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_SLDSYMBOLS` | `FH` | Index of Symbols | 建筑符号集 |
| `YQ_AUTO_AXIS_DIM` | `AZH` | Arrange Axis Symbols | 自动轴号尺寸线 |
| `YQ_SYMBOL_AXIS_C` | `ZH` | Draw Axis Symbols | 连续轴号尺寸线 |
| `YQ_GEODESIC_COORDINATES` | `ZB` | Geodesic Coordinates | 建筑坐标 |
| `YQ_DESIGNED_ELEVATION` | `BG` | Designed Elevation | 建筑标高 |
| `YQ_CONTOUR_ELEVATION` | `XBG` | Contour Elevation | 等高线标高 |
| `YQ_SYMBOL_SECTIONPLANE` | `PQF` | Section Plane Symbol | 平面剖切符号 |
| `YQ_SYMBOL_SECTIONCUTTER` | `DMF` | Section Cutter Symbol | 断面符号 |
| `YQ_SYMBOL_GRADIENT` | `PD` | Slope Symbol | 坡度符号 |
| `YQ_DISCONNECTION_LINE` | `ZX` | Disconnection line | 折断线 |
| `YQ_PIPECUTTING` | `GPX` | Pipe Cutting Symbol | 圆管剖线 |
| `YQ_SYMMETRY_AXIS` | `DCZ` | Symmetry Axis | 对称轴 |
| `YQ_CENTRAL_LINE` | `ZXX` | Central Line | 中心线 |
| `YQ_WIRESURROUND` | `ACC` | Wire Surround | 画电线半圆跨线 |
| `YQ_ERASESURROUND` | `ECC` | Erase Surround | 删电线半圆跨线 |
| `YQ_BENTARROW` | `AAW` | Bent Arrow | 弯箭头 |
| `YQ_ENTRANCEARROW` | `AAE` | Entrance Arrow | 出入口箭头 |

## Indexer Symbols (26)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_SLDINDEXERS` | `SY` | Index of Indexers | 索引标题集 |
| `YQ_IDENTIFIER1` | `SY1` | Section Symbol 1 | 剖切索引号1 |
| `YQ_IDENTIFIER2` | `SY2` | Section Symbol 2 | 剖切索引号2 |
| `YQ_IDENTIFIER3` | `SY3` | Section Symbol 3 | 剖切索引号3 |
| `YQ_ELEVINDEXER4IN1` | `I0` | Elevation Indexer (4in1) | 立面索引号4合1 |
| `YQ_ELEVINDEXER1` | `I1` | Elevation Indexer 1 | 立面索引号1 |
| `YQ_ELEVINDEXER2` | `I2` | Elevation Indexer 2 | 立面索引号2 |
| `YQ_ELEVINDEXER3` | `I3` | Elevation Indexer 3 | 立面索引号3 |
| `YQ_ELEVINDEXER4` | `I4` | Elevation Indexer 4 | 立面索引号4 |
| `YQ_DETAILSYMBOL1` | `XT1` | Detail Drawing Symbol 1 | 详图符号1 |
| `YQ_DETAILSYMBOL2` | `XT2` | Detail Drawing Symbol 2 | 详图符号2 |
| `YQ_INDEXER1` | `S1` | Indexer l | 自设索引符1 |
| `YQ_INDEXER2` | `S2` | Indexer 2 | 自设索引符2 |
| `YQ_INDEXER3` | `S3` | Indexer 3 | 自设索引符3 |
| `YQ_INDEXER4` | `S4` | Indexer 4 | 自设索引符4 |
| `YQ_INDEXER5` | `S5` | Indexer 5 | 自设索引符5 |
| `YQ_INDEXER6` | `S6` | Indexer 6 | 自设索引符6 |
| `YQ_INDEXER7` | `S7` | Indexer 7 | 自设索引符7 |
| `YQ_INDEXER8` | `S8` | Indexer 8 | 自设索引符8 |
| `YQ_INDEXER9` | `S9` | Indexer 9 | 自设索引符9 |
| `YQ_LEADER` | `AAX` | Arrow Leader | 箭头引线 |
| `YQ_MPTLEADER` | `AAXX` | Multi-Point Leader | 多点引线 |
| `YQ_MPTLEADER_Y` | `AAYY` | Vertical Multi-Point Leader | 竖直多点引线 |
| `YQ_LEADER_VERTEXES` | `AAV` | Add/Remove Leader Vertex | 引线增删顶点 |
| `YQ_LEADER_ADDARROW` | `AAJ` | Add Leader Arrows | 引线加箭头 |
| `YQ_DRAWINGTITLE` | `BT` | Decoration Drawing Title | 装饰图标题文字 |

## Statistics Tools (25)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_SLDSTATISTICS` | `TJ` | Index of Statistics | 统计工具集 |
| `XC_SS` | `SS` | Easy Filtered Select | 选择易 |
| `YQ_AUTOSERIALNUMBER` | `ABH` | Auto Serial Number | 自动编号 |
| `YQ_EMPTYTABLE` | `KBG` | Make Empty Table | 等宽空表格 |
| `YQ_TEXT2CENTER` | `BGZ` | Table Texts Aligning | 表格单元文字居中 |
| `YQ_CALC_CELLAREA` | `TMJ` | Cell Area by Texts | 统计区域面积 |
| `YQ_TEXTS2EXCEL` | `T2E` | Texts to Cell Editor | 输出到表格软件 |
| `YQ_TEXTS2ACADTABLE` | `ZBG` | Texts to TABLE | 文字转表格图元 |
| `YQ_WINDOOR_LIST` | `MCB` | Win/Door List | 统计门窗表 |
| `YQ_BLOCK_LIST` | `BBL` | Block List | 统计图块 |
| `YQ_BLOCKATT_LIST` | `SXL` | Block Attributes List | 统计块属性 |
| `YQ_COORDINATE_LIST` | `ZZB` | Collect Coordinates | 找坐标并列表 |
| `YQ_STRING_LIST` | `TTQ` | Collect any Strings | 提取字串并列表 |
| `YQ_MATERIAL_LIST` | `CLB` | Material List | 提取生成材料表 |
| `YQ_CALC_SUMAREA` | `MJ` | Accumulate Area | 统计面积总面积 |
| `YQ_ASSO_AREA` | `PMJ` | Area Link Text | 文字关联面积 |
| `YQ_CALC_PERIMETER` | `ZC` | Accumulate Perimeter | 统计周长总周长 |
| `YQ_ASSO_PERIMETER` | `PZC` | Perimeter Link Text | 文字关联周长 |
| `YQ_CALWEIGHT` | `ZL` | Calculate Weight | 根据密度算重量 |
| `YQ_AREASTAT` | `FTB` | Building Area Statistics | 建筑面积分摊表 |
| `YQ_CALC_ADDITION` | `+` | Addition(+) | 数字的和(＋) |
| `YQ_CALC_SUBTRATION` | `-` | Subtraction(-) | 数字的差(－) |
| `YQ_CALC_MULTIPLICATION` | `*` | Multiplication(*) | 数字的积(×) |
| `YQ_CALC_DIVISION` | `/` | Division(/) | 数字的商(÷) |
| `YQ_CALC_EXPRESSION` | `JS` | Eval. Expression | 计算数学表达式 |

## Text Content (18)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_USERDICT` | `DIC` | User Dictionary | 用户词库管理 |
| `YQ_TRANSLATE` | `FY` | Translate Text | 翻译选中文字 |
| `YQ_UPDTEXTLIST` | `EQ` | Update Form List | 列表刷新文字 |
| `YQ_TEXT` | `TT` | Input a Text | 输入单行文本 |
| `YQ_SUPEREDIT` | `TTE` | Modify any Text | 编辑各种文字 |
| `YQ_DICT2TEXT` | `TTG` | Dictionary to Text | 用字典换字 |
| `YQ_HZ_TEXT` | `CTT` | Create/Input Texts | 新建或输入文本 |
| `YQ_HZ_EDIT` | `CED` | Edit/Output Texts | 编辑或输出文本 |
| `YQ_TEXT_REPLACE` | `TTR` | Cal./Replace Text | 文字替换或计算替换 |
| `YQ_REPLACE_SUBSTRS` | `TTRS` | Replace Substrings | 替换多个文字子串 |
| `YQ_TEXT_APPEND` | `TTA` | Join 2 Texts | 连接多个文字 |
| `YQ_JTEXT` | `TTJ` | Merge Multi-Line Text | 分行合并多文字 |
| `YQ_TEXT_BREAK2` | `TTB` | Break Text | 打断文字为两段 |
| `YQ_ETEXT` | `TTBB` | Text to Characters | 打散文字为字符 |
| `YQ_ARRAY_NUMBERS` | `1234` | Increment Copies | 递增复制数值文字 |
| `YQ_INCREASE_NUMBERS` | `INC` | Add Increment | 数字统一加增量 |
| `YQ_INCREASE_TEXT` | `TTZ` | Increase Texts | 递增数字文字 |
| `YQ_FINDTEXT` | `TTF` | Seek Specific Text | 寻找特定文字 |

## Text Modify (12)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_SLDSTYLES` | `TTN` | New Text Style | 新建字体样式 |
| `YQ_TEXT_CSTYLE` | `TTS` | Set Current Style | 设定当前文字样式 |
| `YQ_TEXT_UPDATE` | `TTU` | Update Text by Style | 选样式更新文字 |
| `YQ_REPLACEFONTS` | `TTRF` | Auto Replace Fonts | 自动替换缺文字档 |
| `YQ_CHANGETEXT` | `TTC` | Change Texts | 批量文字修改排版 |
| `YQ_TEXT_WIDTH` | `TTW` | Change Height/Aspect | 修改高度/高宽比 |
| `YQ_REORDERTEXTS` | `TTPX` | Reorder Table Texts | 文字表格重新排序 |
| `YQ_TEXT_ALIGNMENTLEFT` | `TTL` | Text Alignment Left | 对正方式改为左下 |
| `YQ_TEXT_ALIGNMENTRIGHT` | `TTLL` | Text Alignment Right | 对正方式改为右下 |
| `YQ_TEXT_RESTOREMIRR` | `TTRR` | Restore Mirrored/Rotated Text | 文字镜像/角度恢复 |
| `YQ_TEXT2ATTDEF` | `TTSX` | Convert Texts/Attdefs | 转换文字或属性定义 |
| `YQ_TXTEXP` | `TTX` | Explode Texts to Lines | 炸碎文字为线段 |

## Dimension Draw (26)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_DIM_LINEAR` | `DD` | Dim Linear | 水平垂直线性标注 |
| `YQ_DIM_ALIGNED` | `DDX` | Dim Aligned | 对齐标注 |
| `YQ_DIM_BASELINE` | `DDB` | Dim Baseline | 基线标注 |
| `YQ_DIM_RADIUS` | `DDR` | Dim Radius | 半径标注 |
| `YQ_DIM_DIAMETER` | `DDJ` | Dim Diameter | 直径标注 |
| `YQ_DIM_ANGULAR` | `DDAN` | Dim Angular | 角度标注 |
| `YQ_DIM_ARC` | `DDAR` | Dim Arc Length | 弧长标注 |
| `YQ_DIM_ARC3PTS` | `DDA3` | Dim 3 Point's Arc | 三点弧长 |
| `YQ_DIM_QDIM` | `DDQ` | Dim Quick | 快速标注 |
| `YQ_DIM_CLOSEDSPACE` | `DDZ` | Dim Closed Space | 闭合空间自动标注 |
| `YQ_DIM_PLINE` | `DDZZ` | Dim Pline | 闭合多段线标注 |
| `YQ_DIM_POLYGONSIDES` | `DDSS` | Dim Pline/Lines | 标注多段线/线边长 |
| `YQ_DIM_AXISWD` | `DDW` | Dim Axis/Windows | 门窗及轴线标注 |
| `YQ_DIM_BLOCKS` | `DDWW` | Dim Blocks/Walls | 图块及内墙标注 |
| `YQ_DIM_CUPBOARD` | `DDGZ` | Dim Cupboard | 立面柜子标注 |
| `YQ_DIM_STAIRS` | `DDST` | Dim Steps | 楼梯踏步等分标注 |
| `YQ_DIM_DVD` | `DDVD` | Dim Fix Length | 定数等分标注 |
| `YQ_DIM_INTPTS` | `DDXX` | Dim Break at Inters. | 划线按交点标注 |
| `YQ_DIM_CURVEINTPTS` | `DDCC` | Dim Chord at Inters. | 找交点标注弦长 |
| `YQ_DIM_ARCPARTS` | `DDAC` | Dim Arc at Inters. | 找交点标注弧长 |
| `YQ_DIM_REARRANGE` | `DDP` | Dim Rebuild by Texts | 选数字重建标注 |
| `YQ_DIM_MERGEBASE` | `DDBB` | Dim Merge Baseline | 合并绘制基线标注 |
| `YQ_DIM_SWITCHLAYER` | `DDER` | Switch DIM Layer | 切换标注图层 |
| `YQ_DIM_CSTYLE` | `DDS` | Set Current DimStyle | 设定当前标注样式 |
| `YQ_DIM_UPDATE` | `DDU` | Dim Update by Style | 选样式更新标注 |
| `YQ_DIM_SWITCHSTYLE` | `DDYQ` | Switch YQArch Dimstyle | 切换强制源泉样式 |

## Dimension Modify (20)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_DIM_ADJUST` | `DDAA` | Adjust TEXT Position | 标注文字避让 |
| `YQ_DIM_EXTEND` | `DDE` | Extend Dim Feet | 移动脚点 |
| `YQ_DIM_DIVIDE` | `DD2` | Split Dim | 分裂扩展为多个 |
| `YQ_DIM_MERGE` | `DD1` | Merge Dims | 标注合并 |
| `YQ_DIM_ALIGN` | `DDV` | Align Mline/Feet | 排齐脚点界线 |
| `YQ_DIM_ALIGNDIMLINE` | `DDVV` | Align Mline | 排齐界线 |
| `YQ_DIM_ALIGNPOINTS` | `DDL` | Align Feet | 排齐脚点 |
| `YQ_DIM_EXTLEN` | `DDLE` | Fix Extension Lens | 统一界线长度 |
| `YQ_DIM_ADJUSTBASE` | `DDY` | Adjust Base Spacing | 修正基线间距 |
| `YQ_DIM_BATCHBASE` | `DDYY` | Batch Base Spacing | 批量基线间距 |
| `YQ_DIM_SHOWEXTLINE` | `DD2E` | Show Extension Lines | 显示2脚线 |
| `YQ_DIM_SWITCH_AR` | `DDRA` | Aligned or Rotated | 切换对齐或转角 |
| `YQ_DIM_REVERSE` | `DDFZ` | Overturn Dim Text | 翻转标注文字 |
| `YQ_DIM_FIX` | `DDF` | Lock the Text Content | 固化标注文字 |
| `YQ_DIM_RECOVER` | `DDRE` | Reset Default Value | 标注恢复原值 |
| `YQ_DIM_MMTOM` | `DDM` | Units to Meter | 单位转化为米 |
| `YQ_DIM_ROUND` | `DD0` | Rounds Dim Value | 标注精度取整 |
| `YQ_DIM_NEWTEXT` | `DDN` | New Dim Text | 键入新标注文字 |
| `YQ_DIM_TEDIT` | `DDT` | Move Dim Text | 标注文字移位 |
| `YQ_DIM_HOME` | `DDH` | Reset Dim Text Home | 标注文字复位 |

## Curve Tools (21)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_PLINE_VERTEXES` | `XXV` | Add/Remove Pl Vertex | 多段线增删顶点 |
| `YQ_PLINE_OPTIMIZE` | `XXY` | Optimize Pline | 优化多段线顶点 |
| `YQ_LINE2ARC` | `XXA` | Line to Arc | 线弧转换 |
| `YQ_PLSEGMENT_WIDTH` | `XXW` | Pline Segment Width | 多段线改段宽 |
| `YQ_PLSEGMENT_OFFSET` | `XXS` | Pline Segment Offset | 偏移多段线的一段 |
| `YQ_PLINE_JOIN` | `XXJ` | Join Pline/Arc/Line | 连成多段线 |
| `YQ_PLINE_CLOSE` | `XXC` | Close Pline/Arc/Line | 连成闭合多段线 |
| `YQ_PLINE_REVERSE` | `XXFZ` | Reverse Pline Vertexs | 反转曲线方向 |
| `YQ_WPLINE2WIREFRAME` | `XXF` | W-Pline to Wireframe | 厚度多段线变线框 |
| `YQ_CONNECTVERTEXES` | `LJX` | Connect Vertexes | 连接2多段线顶点 |
| `YQ_OUTLINE` | `LK` | Find Border/Outline | 求边界线/外轮廓线 |
| `YQ_INNERCONTOURS` | `NLK` | Find Inner Contours | 求内部轮廓线 |
| `YQ_INNEROFFSET` | `NLKS` | Inner Contours + Offset | 求内轮廓+偏移 |
| `YQ_TOFREEHAND` | `HW` | Convert to Freehand | 线条抖动 |
| `YQ_BREAK_EQUAL` | `DF` | Break into Equal Parts | 等分曲线 |
| `YQ_2PTSDIVIDE` | `DFX` | Divide by 2 Points | 两点等分 |
| `YQ_ELLIPSE2ARC` | `E2A` | Ellipse to Arcs | 用圆弧模拟椭圆 |
| `YQ_SPLINE2APLINE` | `CCA` | Curve to Arc Pline | 曲线转圆弧多段线 |
| `YQ_SPLINE2XPLINE` | `CCX` | Curve to Line Pline | 曲线转线段多段线 |
| `YQ_CURVE2BOWSTRING` | `CCXX` | Curve to Bowstrings | 等弦长分曲线 |
| `YQ_CURVEPROJECTION` | `CCY` | Curve Projection | 求曲线投影线 |

## Extra Tools (22)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_NUMBERLINES` | `VV` | Number Lines Manage | 数字行管理与应用 |
| `YQ_DOUBLELINE` | `XD` | Double Lines | 绘制双线 |
| `YQ_TRIMDOUBLELINE` | `TX` | Double Lines Scissor | 修剪双线 |
| `YQ_DLINETHICKNESS` | `XDT` | Change Dline Thickness | 修正双线厚度 |
| `YQ_2DOUBLELINE` | `XXD` | Change to Dline | 单线变双线 |
| `YQ_DLINE_OFFSET` | `XDO` | Dline Offset | 双线净距偏移 |
| `YQ_DOUBLELINEAXIS` | `CE` | Axis of Double Lines | 求双线中轴线 |
| `YQ_ALIGNMENT` | `DQ` | Objects Alignment | 对齐图元 |
| `YQ_LEADERALIGN` | `AADQ` | Leaders Alignment | 引线对齐 |
| `YQ_ALIGNFRAME` | `TKTZ` | Align Frame & Line | 图框按线长调整 |
| `YQ_BREAKBYKNIFE` | `BD` | Break by a Knife | 画线切割 |
| `YQ_BREAKBYKNIVES` | `BDD` | Break by Knives | 多线切割 |
| `YQ_BREAKANDERASE` | `BX` | Break/Erase in Curve | 切割删除 |
| `YQ_PASTEDETAILDWG` | `QG` | Copy/Paste the Detail | 切割提取大样图 |
| `YQ_TRANSFORM` | `TF` | Transform | 四边形及其他变形 |
| `YQ_BOUNDINGBOX` | `JX` | Objects Bounding Box | 求矩形外框 |
| `YQ_TOBOUNDINGBOX` | `WK` | Convert to Bounding Box | 变矩形外框 |
| `YQ_MINBOUNDINGBOX` | `XJX` | Minimum Bounding Box | 最小面积矩形框 |
| `YQ_OVERTURN` | `FZ` | Turn Objects | 随意翻转 |
| `YQ_EXCHANGELOCATION` | `JH` | Exchange Location | 图元交换位置 |
| `YQ_COPY2POINTS` | `DZBZ` | Copy to Points | 按点阵布置 |
| `YQ_ASSISTANTLINES` | `FZX` | Assistant Lines | 快捷辅助线 |

## Modify Plus (18)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_SCALE_EACH` | `ASC` | Scale for Each | 图元原地缩放 |
| `YQ_ROTATE_EACH` | `ART` | Rotate for Each | 图元原地旋转 |
| `YQ_MIRROR_EACH` | `AMI` | Mirror for Each | 图元原地镜像 |
| `YQ_SCALEXYZ` | `SCX` | XY Scale | XY不等比缩放 |
| `YQ_DYNAMICCOPY` | `CV` | Dynamic Copy | 动态拷贝 |
| `YQ_STRETCH_D` | `STD` | Stretch with Distance | 定距拉伸 |
| `YQ_MOVE_D` | `VD` | Move with a Distance | 定距移动 |
| `YQ_MOVE_MEMORIAL` | `VR` | Memorial Move | 记忆移动 |
| `YQ_COPY_MEMORIAL` | `CR` | Memorial Copy | 记忆拷贝 |
| `YQ_SUPEROFFSET` | `SF` | Super Offset | 同时偏移 |
| `YQ_EXTENDTOPOINT` | `EXX` | Extend to Point | 延长到点或线段 |
| `YQ_JOIN_ARCLINE` | `FF` | Link Arc/Line/Pline | 连接线/弧 |
| `YQ_CONNECT2GLINES` | `FX` | Connect 2 Group Lines | 对接两组线段 |
| `YQ_QUICKWIPEOUT` | `ZZ` | Add/Remove Wipeouts | 快速加减遮罩 |
| `YQ_BREAKALL` | `BA` | Break All Objects | 交点齐断 |
| `YQ_BREAKERASE` | `TE` | Break and Erase | 打断并删除短线 |
| `YQ_BREAK_AT` | `BB` | Break At A Point | 一点打断 |
| `YQ_BREAK_AT2` | `BF` | Break At 2 Points | 二点打断 |

## Check adn Correct (17)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_CLEAR_Z` | `Z0` | Flatten Out Objects | 拍平图元 |
| `YQ_BLOCK_Z0` | `BBZ0` | Flatten Out Blocks | 拍平图块 |
| `YQ_REMOVE_DUPLICATE` | `RD` | Eliminate Overlapping | 消除重叠相同图元 |
| `YQ_LINEUNION` | `LU` | Merge Overlapping Lines | 合并重叠线 |
| `YQ_LINKLINEARC` | `LX` | Connect Lines/Arcs | 连接断线/断圆弧线 |
| `YQ_LINECLEAN` | `LC` | Remove Pt/Short-Lines | 清除点/短线/空字等 |
| `YQ_ADJUST` | `JZ` | Adjust to grid | 校正对齐到网格 |
| `YQ_OBLIQUE_CORRECTION` | `XGZ` | Oblique Correction | 线段斜改正 |
| `YQ_MERGE` | `XHB` | Dialog Merge | 杂项合并图层等 |
| `YQ_PURGEALL` | `PUA` | Purge All | 清理无用项目 |
| `YQ_PURGEFILES` | `PUF` | Purge DWGs in Folder | 清理文件夹dwg |
| `YQ_CHECKCOLOR` | `CYS` | Check Object's Color | 查图元颜色号 |
| `YQ_FINDNONORTHOLINES` | `BPX` | Find Non-Ortho Lines | 找出不正交的线段 |
| `YQ_UCSMATCH` | `UM` | Find Unmatch WCS Plan | 找不平行WCS平面图元 |
| `YQ_CHECKORTHOAXIS` | `BCZ` | Orthoaxis Check | 线段垂直检测 |
| `YQ_REVCLOUD` | `YX` | Revcloud | 修订云线 |
| `YQ_COMMENTFRAME` | `STK` | Command Frame | 矩形审图框 |

## Block Tools (29)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_HEAPTREES` | `ZW` | Heap Trees | 成片乔灌木 |
| `YQ_LANDSCAPE` | `HJ` | Landscape Analyzing | 环境分析符号 |
| `YQ_BLOCK2BYLAYER` | `BB0` | Change Block's Layer/Color | 改图块内图层颜色 |
| `YQ_BLOCKBASEPOINT` | `BBI` | Change Block Base Pt | 图块改基点 |
| `YQ_BLOCK2NEWNAME` | `BBR` | Block Rename | 图块改名 |
| `YQ_BLOCK_BATCHRENAME` | `BBG` | Blocks Batch Rename | 图块批量改名 |
| `YQ_QUICKDETAILBLOCK` | `BBD` | Make Detail Block | 快速制作大样图块 |
| `YQ_BLOCKSCALE` | `BBS` | Set Block Scale | 设置图块(图框)比例 |
| `YQ_BLOCK_WRITEOUT` | `BBW` | Write Out Blocks | 批量导出图块 |
| `YQ_REPLACEBYDWG` | `BBTD` | Replace by DWG | 用dwg替代图中块 |
| `YQ_QUICKNEWBLOCK` | `BBN` | Make Block Quickly | 快速制作一个图块 |
| `YQ_BLOCK_ADD` | `BBA` | Append to a Block | 往图块中加入图元 |
| `YQ_BLOCK_REMOVE` | `BBE` | Erase Object of Block | 删除块中一个图元 |
| `YQ_BLOCK_COPY` | `BBC` | Copy Objs in a Block | 从图块中复制图元 |
| `YQ_BLOCKWIPEOUT` | `BBZZ` | Add Wipeout to Block | 图块加减遮罩 |
| `YQ_CREATE_MINSERT` | `BBJM` | Create Minsert Block | 制作匿名加密块 |
| `YQ_EXPLODE_MINSERT` | `BBX` | Explode Minsert Blocks | 炸碎图块或匿名块 |
| `YQ_EXPLODE_NBLOCK` | `BBXX` | Explode Nest Block | 王炸嵌套块 |
| `YQ_BLOCKTEXT2ATT` | `BBSX` | Block Text to Attr | 块中文字转为属性 |
| `YQ_MODIFY_ATT` | `SXG` | Modify Attributes | 修改块内属性域 |
| `YQ_INCREASE_ATT` | `SXZ` | Increase Attributes | 递增块内属性域 |
| `YQ_CHANGEATTS` | `SXC` | Change Attributes | 批量处理块属性 |
| `YQ_BLOCKATT2TEXT` | `SXT` | Change Attr to Text | 提取块内属性为文字 |
| `YQ_ERASE_BLKATT` | `SXE` | Erase Attr in Block | 删除块内属性 |
| `YQ_BLOCKS` | `KK` | YQ Block Library | 内部图库 |
| `YQ_BLOCKVIEWER` | `BV` | User Block Library | 用户图库 |
| `YQ_BLOCKVIEWER1` | `BV1` | User Block Library1 | 用户图库1 |
| `YQ_BLOCKVIEWER2` | `BV2` | User Block Library2 | 用户图库2 |
| `YQ_BLOCKVIEWER3` | `BV3` | User Block Library3 | 用户图库3 |

## Hatching Tools (21)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_HATCHKEYS` | `HHSC` | Hatching Shortcuts | 设置填充图案快捷键 |
| `YQ_HATCHINGSCALE` | `XTC` | Hatching & Pattern Scale | 改填充及比例 |
| `YQ_HATCH_QUICK` | `TC` | Quick Hatching | 快捷填充 |
| `YQ_HATCH_MATCH` | `TCT` | Hatching by Template | 选模板填充 |
| `YQ_HATCH_SLIDE` | `TCC` | Parameter/Slids Hatching | 参数及幻灯片填充 |
| `YQ_HATCH_NEWBASE` | `HHI` | Hatching Base Point | 设/移Hatch基准点 |
| `YQ_HATCH_ANGLE` | `HHA` | Hatching Angle | 修改填充角度 |
| `YQ_HATCH_BORDER` | `HHB` | Hatching Border | 重建填充图案边界 |
| `YQ_HATCH_CLIPPING` | `HHJ` | Hatching Clipping | 剪裁填充图案 |
| `YQ_HATCH_SPLIT` | `HHX` | Split Hatching | 拆分填充图案 |
| `YQ_HATCH_UNION` | `HHU` | Hatching Union | 合并填充图案 |
| `YQ_HATCH_DISASSO` | `HHGL` | Hatching Disassociate | 去除填充关联 |
| `YQ_MKPAT` | `MP` | Make Hatch .PAT 1mm | 制作Hatch图案1mm |
| `YQ_MKPAT1` | `MP1` | Make Hatch .PAT 1:1 | 制作Hatch图案1:1 |
| `YQ_MKPAT_BYHATCH` | `MPP` | Make .PAT by Hatch | 提取制作填充图案 |
| `YQ_LTYPEKEYS` | `LTSC` | LineType Shortcuts | 设置线型快捷键 |
| `YQ_LTSCALE` | `XT` | LineType & Scale | 改线型及比例 |
| `YQ_LTSWITCH` | `XTS` | Linetype Switch | 切换线型 |
| `YQ_PUTLTSCALE` | `PLTS` | Replace Linetype Scale | 替换同线型比例 |
| `YQ_MKLINETYPE` | `MLT` | Make Linetype | 制作字符线型 |
| `YQ_LOADLINETYPE` | `LLT` | Load linetypes | 载入线型 |

## Layer Tools (29)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_LAYER_2CURRENT` | `ERC` | Change to Current Layer | 改到当前图层 |
| `YQ_LAYER_NEW` | `ERN` | Make a New Layer | 新建图层 |
| `YQ_LAYER_CURRENT` | `ERS` | Set Current Layer | 设定当前图层 |
| `YQ_LAYER_SAVERESTORE` | `ERR` | Save/Restore Layer Status | 保存与恢复图层开关状态 |
| `YQ_WLAYER` | `ERQ` | Wildcard Layer's Manager | 通配符图层管理 |
| `YQ_LAYER_ISO` | `ERD` | Isolate Layers | 关闭非选图层 |
| `YQ_LAYER_OFF` | `ERF` | Turn Off Layers | 关闭图层 |
| `YQ_LAYER_OFF_ALL` | `ERAF` | Turn Off All Layers | 关闭全部图层 |
| `YQ_LAYER_ON` | `ERA` | Turn On Layers | 打开图层 |
| `YQ_LAYER_ON_ALL` | `ERAA` | Turn On All Layers | 打开全部图层 |
| `YQ_LAYER_ON2OFF` | `ERV` | All Layers On/Off | 切换全部图层开关 |
| `YQ_LAYER_LOCK` | `ERL` | Lock Layers | 锁定图层 |
| `YQ_LAYER_ISO_LOCK` | `ERDL` | Isolate & Lock Layers | 锁定非选图层 |
| `YQ_LAYER_UNLOCK` | `ERU` | Unlock Layers | 解锁图层 |
| `YQ_LAYER_FREEZE` | `ERZ` | Freeze Layers | 冻结图层 |
| `YQ_LAYER_ISO_FREEZE` | `ERDZ` | Isolate & Freeze Layers | 冻结非选图层 |
| `YQ_LAYER_THAW` | `ERT` | Thaw Out Layers | 解冻图层 |
| `YQ_LAYER_NOFF` | `ERBF` | Turn Off Layer in Block | 关闭块内图层 |
| `YQ_LAYER_NFREEZE` | `ERBZ` | Freeze Layer in Block | 冻结块内图层 |
| `YQ_LAYER_SHOWALL` | `ERER` | Thaw/Unlock/Open All Layers | 解冻/解锁/打开全部图层 |
| `YQ_LAYER_REPLACE` | `ERTD` | Batch Replace Layers | 批量替换图层 |
| `YQ_LAYER_BATCHRENAME` | `ERG` | Layers Batch Rename | 图层批量改名 |
| `YQ_MERGE_LAYER` | `ERM` | Merge Layers | 合并图层 |
| `YQ_FORMLAYBYCOLOR` | `C2ER` | Form Layers by Color | 按图元颜色重新分层 |
| `YQ_LAYERKEYS` | `ERSC` | Layer Shortcuts | 设置图层快捷键 |
| `YQ_WLAYERKEYS` | `ERW` | Wildcard Matching Layer | 设置通配符图层快捷键 |
| `YQ_COLORKEYS` | `ERK` | Color Shortcuts | 设置颜色快捷键 |
| `YQ_OUTPUTLAYERS` | `ERO` | Output Layers Text | 导出图层文件 |
| `YQ_INPUTLAYERS` | `ERI` | Input Layers Text | 导入图层文件 |

## Viewport Tools (32)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_VPLAYER_MANAGER` | `VVC` | Viewport Layer Manager | 管理视口图层 |
| `YQ_VPLAYER_FREEZE` | `VVZ` | Freeze Viewport Layers | 冻结视口图层 |
| `YQ_VPLAYER_NFREEZE` | `VVBZ` | Freeze VP Layer in Block | 冻结视口块内图层 |
| `YQ_VPLAYER_THAW` | `VVT` | Thaw Out VP Layers | 解冻视口图层 |
| `YQ_VPLAYER_ISO` | `VVDZ` | Isolate Layers in Viewport | 隔离视口图层 |
| `YQ_VPLAYER_ISOALL` | `VVZZ` | Isolate Layers in Other VPs | 隔离其他视口层 |
| `YQ_VPLAYER_GRAY` | `VVH` | Grayed VP Layers | 视口图层变色 |
| `YQ_VPLAYER_RECOVER` | `VVHF` | Recover VP Layer Color | 还原视口层颜色 |
| `YQ_VIEWPORT_NEW` | `VVN` | Make a New Vport | 新建视口 |
| `YQ_VIEWPORT_SPLIT` | `VV2` | Viewport Split | 拆分视口 |
| `YQ_MODEL2VIEWPORT` | `MVV` | New Vport from Model | 模型范围转视口 |
| `YQ_CURVE2VIEWPORT` | `XXVV` | Curves to Viewports | 闭合曲线变视口 |
| `YQ_VIEWPORT_SCALE` | `VVS` | Set Vport Scale | 设定视口比例 |
| `YQ_SCALEVPS` | `VVSC` | Scale Viewports | 缩放视口外框及比例 |
| `YQ_VIEWPORT_SYNC` | `VVDQ` | Vports Sync | 对齐视口内容 |
| `YQ_VIEWPORT_PAN` | `VVP` | Viewport pan | 平移视口视图 |
| `YQ_VIEWPORT_LOCK` | `VVL` | Lock Vport | 锁定视口 |
| `YQ_VIEWPORT_LOCK_ALL` | `VVAL` | Lock All Vports | 锁定全部视口 |
| `YQ_VIEWPORT_UNLOCK` | `VVU` | Unlock Vport | 解锁视口 |
| `YQ_VIEWPORT_UNLOCK_ALL` | `VVAU` | Unlock All Vports | 解锁全部视口 |
| `YQ_VIEWPORT_ISO` | `VVD` | Isolate Viewports | 关闭非选视口 |
| `YQ_VIEWPORT_OFF` | `VVF` | Viewports Off | 关闭视口 |
| `YQ_VIEWPORT_OFF_ALL` | `VVAF` | Set All Vports off | 关闭全部视口 |
| `YQ_VIEWPORT_ON` | `VVA` | Viewports On | 打开视口 |
| `YQ_VIEWPORT_ON_ALL` | `VVAA` | Set All Vports on | 打开全部视口 |
| `YQ_VIEWPORT2PSPACE` | `VVBB` | Copy to Paper Space | 视口转布局块 |
| `YQ_LAYOUT_BATCHRENAME` | `TZG` | Layouts Batch Rename | 布局批量改名 |
| `YQ_FRAMES2LAYOUTS` | `TZF` | Frames to Layouts | 图框拆分为布局 |
| `YQ_FRAMEDIVIDED` | `TZFG` | Frame Range Divideds | 图纸绘图区分割 |
| `YQ_UCSDIR` | `VVR` | Rotate VPort's Dir. | 旋转立面视图方向 |
| `YQ_SNAPSHOT` | `KZ` | Snapshot of a View | 视图快照 |
| `YQ_HYPERLINK` | `CLJ` | Hyperlink Last View | 超链接及视图管理 |

## Matching Brush (15)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_MATCH_BLOCK` | `SSB` | Match Block | 刷子.匹配/替换图块 |
| `YQ_MATCH_DYNPROPS` | `SSD` | Match Dynamic Block | 刷子.匹配动态块属性 |
| `YQ_MATCH_ROTATION` | `SSA` | Match Rotation Angle | 刷子.匹配角度 |
| `YQ_MATCH_LAYER` | `SSER` | Match Layer | 刷子.匹配图层 |
| `YQ_MATCH_COLOR` | `SSC` | Match Color | 刷子.匹配颜色 |
| `YQ_MATCH_LAYERCOLOR` | `SSCC` | Match Layer/Color | 刷子.匹配图层与颜色 |
| `YQ_MATCH_VPLAYER` | `SSVV` | Match Viewport Layers | 刷子.匹配视口图层状态 |
| `YQ_MATCH_CONTENT` | `SST` | Match Text Content | 刷子.匹配文字内容 |
| `YQ_MATCH_TEXTS` | `SSTT` | Match Content of Texts | 刷子.匹配多个文字内容 |
| `YQ_MATCH_STYLE` | `SSST` | Match Text Style | 刷子.匹配文字样式 |
| `YQ_MATCH_TEXTHEIGHT` | `SSH` | Match Text Height | 刷子.匹配文字高度 |
| `YQ_MATCH_TAGTEXT` | `SSQ` | Match Text by Tag | 刷子.匹配属性标签内容 |
| `YQ_MATCH_WIDTH` | `SSW` | Match Pline Width | 刷子.匹配多段线宽度 |
| `YQ_MATCH_LINETYPE` | `SSXT` | Match Linetype | 刷子.匹配线形 |
| `YQ_MATCH_THICKNESS` | `SSTH` | Match Thickness | 刷子.匹配竖向厚度 |

## Other Tools (20)

| Command | Alias | English name | Chinese name |
|---|---|---|---|
| `YQ_BATCHPLOT` | `BPT` | Plot in Batches | 选图框批量打印 |
| `YQ_CATALOG` | `DWGL` | Drawing Catalog | 编制图纸目录 |
| `YQ_OUTPUTDWGS` | `DWGS` | Output DWGs in Batches | 选图框归档图纸 |
| `YQ_ARRANGEDWGS` | `DWGA` | Arrange Frames/DWGs | 排列合并图档 |
| `YQ_2BYLAYER` | `EE0` | Reset Layer/Color | 重设图元图层/颜色 |
| `YQ_HIDESELECT` | `EEF` | Hide Entities | 隐藏选择图元 |
| `YQ_HIDEUNSELECT` | `EED` | Hide Unselected Ent. | 隐藏非选择图元 |
| `YQ_DISPLAYHIDE` | `EEA` | Display Temp. Hidden | 显示临时隐藏图元 |
| `YQ_DISPLAYALL` | `EEAA` | Display All Entities | 强制显示全部图元 |
| `YQ_QUICKGROUP` | `GGN` | Make a Group | 快速制作一个编组 |
| `YQ_EXPLODEGROUP` | `GGX` | Explodes a Group | 解散一个编组 |
| `YQ_GROUP_ADD` | `GGA` | Append to a Group | 加入一个编组 |
| `YQ_GROUP_REMOVE` | `GGE` | Erase from a Group | 删除编组中图元 |
| `YQ_GROUP_SEPARATE` | `GGS` | Separate from a Group | 从编组中分离图元 |
| `YQ_PURGEGROUP` | `GGP` | Purge Groups | 清除无用编组 |
| `YQ_SWITCH_DYNAMIC` | `DTYQ` | Switch YQArch Dynamic | 切换是否使用动态 |
| `YQ_DRAWCLIPBOARD` | `ZTB` | Draw from Excel Clipboard | 画出Excel粘贴板坐标 |
| `YQ_ACAD2KML` | `A2K` | Output to Google Earth | 输出到谷歌地球 |
| `YQ_COMMANDFINDER` | `ZML` | YQarch Command Finder | 源泉设计命令查找 |
| `YQ_LASTYQCMD` | `QQ` | Last YQarch Command | 重复上个源泉命令 |

## Test results, 2026-11-09 (approved isolated test)

**Setup.** Tests used a sandbox copy of YQArch (`outputs\yqarch-test\YQArch`), a throw-away AutoCAD profile `YQTEST` whose support path points at the copy, and copied drawings. Your AutoCAD session stayed open and untouched. Afterwards, the original `C:\yqarch` was re-hashed: 0 of 655 files changed. `YQTEST` was deleted and the default profile was restored. Note that `acad.exe /p YQTEST` makes the test profile the default, which the harness now undoes. To repeat a test: `scripts\yqarch_probe.ps1 -Name <test> -Body <input lines>`.

| Test | Result |
|---|---|
| Load in Core Console (`accoreconsole`, isolated profile) | **Fails:** `bad argument type: VLA-OBJECT nil`. `yqarch.vlx` needs ActiveX, which only full AutoCAD has. YQArch cannot run headless. |
| Load in full AutoCAD 2025 (`acad.exe /p YQTEST /b script`) | **Works.** 685 `C:` command functions are defined, more than the 477 the shortcut list names. |
| `YQ_VER` | **Works:** `YQArch v6.7.4c 2023/07/22`. |
| `YQ_WALL` (`WW`), points typed in a script | **Works.** Draws double-line walls as LINEs on layer `WALL`, 200 mm thick, centre-aligned, and trims crossings. Prompt: `Wall's start point or [Wall layer/Thickness/align Center/align Left/align Rigtht/window line(X)/Undo]`, repeated per point; Enter ends. |
| `YQ_HOLE_DOOR` (`AD`), `YQ_HOLE_WIN` (`AW`) | **Not scriptable.** The prompt `Pick a wall to open or [Style/pick style(X)/hole&pier Width/switch at Center]` (defaults: door hole 900, pier 200; window 1500, centred) accepts the pick, then waits for live mouse input or a dialog. |
| `YQ_DIM_LINEAR` (`DD`), `YQ_TEXT` (`TT`) | **Not scriptable on a new drawing.** Both stop at `Preset the current drawing scale and continue...` and open a dialog. |
| `YQ_SETDWGSCALE` (`SD`) | **Not scriptable.** Shows `Drawing scale is <1:N>`, asks `Select architectural symbols:`, then opens a dialog. |
| Startup timing | YQArch's startup sets `CMDECHO` to 0, and the first command after startup can lose its input. The harness restores `CMDECHO` and runs `YQ_VER` as a warm-up. Without the warm-up, `YQ_WALL` stopped after two points. |
| Repeat behaviour | Pressing Enter at `Command:` re-runs the last YQArch command, so scripts must give exactly one blank line per prompt. |

**What this means.** YQArch is an interactive drafting toolkit, built around mouse picks, drag previews and dialogs. It is not a scripting API. The reliable automation path is the one this project already uses: generate geometry with `archcad`, then open the drawing in AutoCAD, where you use YQArch by hand for detailing. Its wall command could replace our own wall lines, but it adds nothing our generator lacks. Commands that open dialogs would need GUI automation of the dialogs (for example UI Automation on the AutoCAD window). That is brittle and was not attempted.

## Automation route (original plan, updated by the results above)

1. Copy the AutoCAD profile and a synthetic drawing under `outputs\`. Never use the live profile or user drawings.
2. Load YQArch there with its own loader (`yqstart.lsp`), the same way AutoCAD's startup already does.
3. Drive one command at a time through the AutoCAD MCP or a `.scr` script, for example `YQ_WALL` (`WW`), then `YQ_HOLE_DOOR` (`AD`), then `YQ_DIM_LINEAR` (`DD`).
4. Record the prompt sequence, the entities and layers created, and errors, here.
5. Wrap the commands that pass in `archcad.adapters.yqarch` behind an explicit opt-in.
