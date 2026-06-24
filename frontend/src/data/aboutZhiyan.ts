export interface AboutFeature {
  title: string
  description: string
  scenario: string
}

export interface AboutStep {
  title: string
  description: string
}

export interface AboutScreenshot {
  title: string
  description: string
  image: string
}

export interface AboutModule {
  key: string
  title: string
  summary: string
  screenshots: AboutScreenshot[]
}

export interface AboutCase {
  title: string
  description: string
  highlights: string[]
  biliUrl?: string
  videoUrl?: string
  coverUrl?: string
}

export interface TeamMember {
  name: string
  note?: string
  photoUrl?: string
}

export interface TeamPhase {
  phase: string
  period: string
  members: TeamMember[]
}

export const aboutIntroParagraphs = [
  '知砚是一个面向文科方向研究需求的多源数据科研支持平台，致力于解决高校研究者在非结构化数据处理过程中存在的技术门槛高、研究流程分散、分析效率不足等问题。',
  '平台依托自然语言处理、机器学习与数据可视化等关键技术，构建了集新闻数据采集、个人知识库管理、情感分析、聚类分析、回归分析、社会网络分析、可视化展示与研究报告生成于一体的综合性科研支持体系。',
  '平台以文科科研实际需求为导向，突出“低门槛、智能化、一体化”的设计理念，帮助研究者快速完成研究资料获取、数据整理、模型分析、图表展示和成果输出，形成完整的科研工作闭环。',
]

export const aboutFeatures: AboutFeature[] = [
  {
    title: '数据采集',
    description: '关键词搜索采集新闻文章，支持时间、地区、来源等条件筛选。',
    scenario: '快速获取研究语料',
  },
  {
    title: '知识库管理',
    description: '收藏文章、上传本地资料，统一管理研究素材。',
    scenario: '文献归档与复用',
  },
  {
    title: '数据分析',
    description: '聚类、情感、社会网络等多算法一键分析。',
    scenario: '快速提炼文本规律',
  },
  {
    title: '可视化展示',
    description: '词云、散点图、关系网络图等交互式可视化。',
    scenario: '直观呈现分析结果',
  },
  {
    title: '报告生成',
    description: '结合分析结果与研究目标，AI 自动生成研究报告。',
    scenario: '科研成果快速输出',
  },
]

export const aboutWorkflow: AboutStep[] = [
  {
    title: '1. 数据采集',
    description: '围绕研究主题检索新闻、查看全文并完成收藏。',
  },
  {
    title: '2. 知识库整理',
    description: '将素材按研究主题归档，为后续分析准备样本。',
  },
  {
    title: '3. 数据分析与可视化',
    description: '选择算法一键分析，快速查看图表结果与结构化概览。',
  },
  {
    title: '4. 报告生成',
    description: '结合研究目标与分析结果，生成可保存的研究报告。',
  },
]

export const aboutModules: AboutModule[] = [
  {
    key: 'collect',
    title: '数据采集与知识库管理',
    summary:
      '从首页检索到文章收藏，再到知识库集中管理，知砚将分散的研究素材整合到统一工作流中。',
    screenshots: [
      {
        title: '首页与登录入口',
        description: '完成登录后即可从首页顶部导航进入核心功能模块。',
        image: '/about-zhiyan/manual/image1.png',
      },
      {
        title: '首页搜索结果',
        description: '首页搜索栏支持围绕研究主题快速检索新闻内容。',
        image: '/about-zhiyan/manual/image4.png',
      },
      {
        title: '数据采集页检索',
        description: '在数据采集模块中可按时间范围、地区和来源进一步筛选。',
        image: '/about-zhiyan/manual/image3.png',
      },
      {
        title: '知识库管理',
        description: '在我的知识库中统一管理已收藏文章与本地上传资料。',
        image: '/about-zhiyan/manual/image8.png',
      },
    ],
  },
  {
    key: 'analyse',
    title: '数据分析',
    summary:
      '选择知识库和算法后，平台会自动完成分析并给出图表与文字概览，降低非技术用户的操作门槛。',
    screenshots: [
      {
        title: '分析配置页',
        description: '在分析页面中选择知识库与分析算法并发起任务。',
        image: '/about-zhiyan/manual/image10.png',
      },
      {
        title: '分析结果展示',
        description: '分析完成后可查看散点图、词云图、情感图与社会网络图。',
        image: '/about-zhiyan/manual/image12.png',
      },
    ],
  },
  {
    key: 'visualise',
    title: '可视化展示',
    summary:
      '个人成果与公开仪表盘统一进入可视化模块，支持交互式预览与研究主题切换。',
    screenshots: [
      {
        title: '可视化主页',
        description: '查看平台公开仪表盘和个人保存的分析成果。',
        image: '/about-zhiyan/manual/image14.png',
      },
      {
        title: '可视化大屏预览',
        description: '进入大屏后可按维度切换并查看节点权重与关系强度。',
        image: '/about-zhiyan/manual/image17.png',
      },
    ],
  },
  {
    key: 'report',
    title: '研究报告生成',
    summary:
      '平台支持围绕明确的研究目标，结合知识库与已保存分析结果自动生成结构化研究报告。',
    screenshots: [
      {
        title: '报告配置页面',
        description: '选择知识库、输入研究目标并关联分析结果作为证据材料。',
        image: '/about-zhiyan/manual/image19.png',
      },
      {
        title: '流式报告生成',
        description: '右侧预览区会实时输出包含摘要、引言、分析结果和结论的内容。',
        image: '/about-zhiyan/manual/image21.png',
      },
      {
        title: '历史报告沉淀',
        description: '已生成报告可保存到历史记录中，持续积累研究成果。',
        image: '/about-zhiyan/manual/image23.png',
      },
    ],
  },
  {
    key: 'profile',
    title: '个人中心',
    summary:
      '个人中心用于管理个人资料，并统一查看知识库文章、分析记录和历史报告。',
    screenshots: [
      {
        title: '个人中心',
        description: '可编辑个人信息，并在“我的研究”中查看研究沉淀。',
        image: '/about-zhiyan/manual/image25.png',
      },
    ],
  },
]

export const aboutCases: AboutCase[] = [
  {
    title: '知砚平台案例演示',
    description: '通过完整演示视频，帮助用户快速理解知砚平台从检索、分析到报告生成的全流程操作。',
    highlights: [],
    videoUrl: '/about-zhiyan/cases/知砚最新演示视频.mp4',
    coverUrl: '/about-zhiyan/cases/知砚最新演示视频-封面.jpg',
  },
]

export const teamLeads = {
  advisor: '李宇耀',
  leader: '李亚奇',
  leaderPhotoUrl: '/about-zhiyan/team/李亚奇.jpg',
}

export const teamPhases: TeamPhase[] = [
  {
    phase: '第一阶段',
    period: '2025.9 - 2026.2',
    members: [
      { name: '李恒', photoUrl: '/about-zhiyan/team/李恒.jpg' },
      { name: '段逸航', photoUrl: '/about-zhiyan/team/段逸航.jpg' },
      { name: '孙浩铭', photoUrl: '/about-zhiyan/team/孙浩铭.jpg' },
      { name: '袁帅', photoUrl: '/about-zhiyan/team/袁帅.jpg' },
      { name: '胡翔宇', photoUrl: '/about-zhiyan/team/胡翔宇.jpg' },
      { name: '张泳钊', photoUrl: '/about-zhiyan/team/张泳钊.jpg' },
    ],
  },
  {
    phase: '第二阶段',
    period: '2026.3 - 至今',
    members: [
      { name: '李恒', photoUrl: '/about-zhiyan/team/李恒.jpg' },
      { name: '段逸航', photoUrl: '/about-zhiyan/team/段逸航.jpg' },
      { name: '孙浩铭', photoUrl: '/about-zhiyan/team/孙浩铭.jpg' },
      { name: '袁帅', photoUrl: '/about-zhiyan/team/袁帅.jpg' },
      { name: '胡翔宇', photoUrl: '/about-zhiyan/team/胡翔宇.jpg' },
      { name: '张泳钊', photoUrl: '/about-zhiyan/team/张泳钊.jpg' },
      { name: '李嘉禾', photoUrl: '/about-zhiyan/team/李嘉禾.jpg' },
      { name: '廖煜骞', photoUrl: '/about-zhiyan/team/廖煜骞.jpg' },
    ],
  },
]

export const internationalTeam: TeamMember[] = [
  { name: '刘旦昇', note: '泰国团队成员', photoUrl: '/about-zhiyan/team/刘旦昇.jpg' },
  { name: '余雅楠', note: '泰国团队成员', photoUrl: '/about-zhiyan/team/余雅楠.jpg' },
  { name: '张伟峰', note: '泰国团队成员', photoUrl: '/about-zhiyan/team/张伟峰.jpg' },
]
