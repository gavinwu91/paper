export const places = [
  { name:'酒店', spot:'客房的那扇窗', text:'床头的抽纸、浴室的卷纸和洗手台旁的擦手纸，分别对应客房内的三个补给点。', ids:['facial-tissues','toilet-roll','hand-towels'], x:28, y:38 },
  { name:'家庭', spot:'回家后的第一餐', text:'厨房里擦净备餐台，餐桌上递一张抽纸，浴室里换一卷新纸。把家中常用的几样一起列出来。', ids:['kitchen-towels','facial-tissues','toilet-roll'], x:50, y:37 },
  { name:'小饭店', spot:'街角的一张餐桌', text:'堂食摆台用餐巾纸，外带饮品配小方巾，备餐区另列厨房纸。按桌数和外带单量分别估算。', ids:['napkins','cocktail-napkins','kitchen-towels'], x:68, y:66 },
  { name:'学校', spot:'课间的洗手台', text:'教学楼洗手间先核对卷纸架和擦手纸盒的尺寸，再按楼层、点位及补充频次整理需求。', ids:['jumbo-roll','hand-towels'], x:83, y:31 },
  { name:'购物中心', spot:'周末，商场开门之前', text:'同一座商场，影院散场后的洗手间和工作日的办公区，用量可能差很多。按楼层记录纸架型号，把周末和工作日的领用量分开统计，再合成补货清单。', ids:['jumbo-roll','hand-towels','facial-tissues'], x:24, y:49 },
  { name:'机关单位', spot:'从办事大厅到会议室', text:'办事大厅的洗手区按纸架选纸，会议室和接待室按桌面纸盒选纸。分别写下使用部门、包装要求和收货点位，方便经办人核对。', ids:['hand-towels','jumbo-roll','facial-tissues'], x:51, y:32 },
  { name:'度假村', spot:'入住高峰前的客房和宴会厅', text:'客房用纸随入住间夜变化，宴会餐巾纸则跟着餐位走。先把两笔用量分开，再标明客房楼、餐厅和公共洗手间各自的补货位置。', ids:['toilet-roll','facial-tissues','napkins','hand-towels'], x:77, y:62 },
  { name:'楼宇物业', spot:'跟着保洁员巡一栋楼', text:'写字楼先看公共洗手间：核对大盘纸架的卷径，再看洗手台的擦手纸盒。住宅楼从物业服务中心和业主活动室盘点，园区则按楼栋记录保洁间的领用量。集中采购时，把要送到哪个项目、哪栋楼写进清单。', ids:['jumbo-roll','hand-towels','facial-tissues'], x:36, y:77 },
]

export const neighborhoods = [
  { name:'生活街区', image:'paper-city', alt:'折纸酒店、住宅、小饭店和学校', places:places.slice(0,4) },
  { name:'公共空间与度假区', image:'paper-district', alt:'纸艺购物中心、公共服务楼与度假庭院', places:places.slice(4) },
]
