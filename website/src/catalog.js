export const company = {
  name: '北京海盛鼎铭商贸有限公司',
  location: '北京市通州区',
  phone: '',
  email: '',
}

export const products = [
  { id: 'toilet-roll', name: '卷纸', category: '卫浴用纸', intro: '适用于酒店客房、办公室及日常卫浴补充。', checks: '卷宽、卷径、层数、单卷包装' },
  { id: 'jumbo-roll', name: '大盘纸', category: '卫浴用纸', intro: '适用于公共卫生间，选型时可先核对现有纸架。', checks: '卷径、纸芯内径、卷宽、纸架型号' },
  { id: 'napkins', name: '餐巾纸', category: '餐饮用纸', intro: '适用于餐桌摆台、宴会及外带配餐。', checks: '展开尺寸、折叠方式、层数、包装方式' },
  { id: 'cocktail-napkins', name: '小方巾', category: '餐饮用纸', intro: '适用于咖啡、茶饮、甜品及小食。', checks: '折后尺寸、层数、单包装数量' },
  { id: 'facial-tissues', name: '抽纸', category: '空间用纸', intro: '适用于酒店客房、办公桌面及接待区。', checks: '抽数、单张尺寸、盒装或软包' },
  { id: 'hand-towels', name: '擦手纸', category: '卫浴用纸', intro: '适用于公共洗手区与独立擦手纸架。', checks: '展开尺寸、折叠方式、纸架开口' },
  { id: 'kitchen-towels', name: '厨房纸', category: '餐饮用纸', intro: '适用于备餐台和厨房日常擦拭。', checks: '单张尺寸、卷装形式、使用要求' },
]

export const scenes = [
  { name: '酒店 / 度假村', icon: 'BedDouble', intro: '从客房、早餐厅到大堂洗手间，按使用区域汇总纸品需求。', ids: ['toilet-roll', 'facial-tissues', 'napkins', 'hand-towels'] },
  { name: '餐饮 / 茶饮', icon: 'Utensils', intro: '把桌面摆台、外带配餐和后厨擦拭分开选型。', ids: ['napkins', 'cocktail-napkins', 'kitchen-towels'] },
  { name: '楼宇物业', icon: 'Building2', intro: '写字楼按洗手间点位选纸，住宅小区按物业服务中心和活动室盘点，园区按楼栋汇总。询价时可注明各项目的收货位置。', ids: ['jumbo-roll', 'hand-towels', 'facial-tissues'] },
  { name: '企业 / 办公', icon: 'BriefcaseBusiness', intro: '汇总办公桌面、来访接待、茶水间和卫浴的常用纸品。', ids: ['facial-tissues', 'toilet-roll', 'kitchen-towels'] },
  { name: '购物中心', icon: 'Building2', intro: '按楼层和洗手间点位核对纸架，区分工作日与周末用量。', ids: ['jumbo-roll', 'hand-towels', 'facial-tissues'] },
  { name: '机关单位', icon: 'BriefcaseBusiness', intro: '按办事大厅、会议室和公共洗手区分别汇总需求。', ids: ['facial-tissues', 'hand-towels', 'jumbo-roll'] },
  { name: '学校', icon: 'Building2', intro: '按教学楼、楼层和洗手台点位核对出纸方式和补充频次。', ids: ['jumbo-roll', 'hand-towels'] },
]

// Approximate district reference points, in latitude/longitude order.
export const districts = [
  { name: '通州', position: [39.90, 116.66] },
  { name: '朝阳', position: [39.93, 116.44] },
  { name: '海淀', position: [39.96, 116.30] },
  { name: '东城', position: [39.93, 116.41] },
  { name: '西城', position: [39.91, 116.36] },
  { name: '丰台', position: [39.86, 116.28] },
  { name: '石景山', position: [39.90, 116.22] },
  { name: '大兴', position: [39.73, 116.34] },
  { name: '顺义', position: [40.13, 116.65] },
  { name: '昌平', position: [40.22, 116.23] },
  { name: '房山', position: [39.75, 116.14] },
  { name: '门头沟', position: [39.94, 116.10] },
  { name: '怀柔', position: [40.32, 116.63] },
  { name: '平谷', position: [40.14, 117.11] },
  { name: '密云', position: [40.38, 116.84] },
  { name: '延庆', position: [40.46, 115.97] },
]

export function productPath(id) {
  return '/products/' + id + '/'
}
