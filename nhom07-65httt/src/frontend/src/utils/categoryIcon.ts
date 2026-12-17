export function categoryIconFor(name: string, slug = '', savedIcon: string | null = null) {
  const key = ` ${`${name} ${slug}`
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/gi, 'd')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim()} `

  const mappings: Array<[string[], string]> = [
    [['tien', 'money', 'cash', 'currency', 'tai chinh', 'finance', 'budget', 'accounting', 'ke toan', 'dau tu', 'investment', 'chung khoan'], '💰'],
    [['giay', 'paper', 'document', 'tai lieu', 'van ban', 'ho so', 'pdf', 'word'], '📄'],
    [['tri tue nhan tao', 'artificial intelligence', 'machine learning', 'deep learning', 'robot', 'ai'], '🤖'],
    [['kinh doanh', 'business', 'startup', 'khoi nghiep'], '💼'],
    [['ky nang mem', 'soft skill', 'giao tiep', 'lanh dao', 'phat trien ca nhan'], '🌟'],
    [['marketing', 'seo', 'quang cao', 'content', 'noi dung so', 'advertising'], '📢'],
    [['ngon ngu', 'language', 'tieng anh', 'tieng nhat', 'tieng han'], '🌍'],
    [['thiet ke', 'design', 'ui ux', 'do hoa', 'sang tao'], '🎨'],
    [['lap trinh', 'programming', 'web', 'phan mem', 'software', 'code', 'developer'], '💻'],
    [['khoa hoc', 'science', 'nghien cuu'], '🔬'],
    [['suc khoe', 'health', 'y te', 'the thao', 'fitness'], '🏃'],
    [['giao duc', 'education', 'giang day', 'hoc tap', 'book', 'sach'], '📚'],
  ]

  const match = mappings.find(([keywords]) => keywords.some(keyword => key.includes(` ${keyword} `)))
  return match?.[1] ?? savedIcon ?? '📚'
}
