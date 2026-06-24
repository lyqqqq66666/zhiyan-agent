import { getNetworkGraphData } from "@/api/SecondApi/visualise";

export const domains = [
  { id: 'ir', name: '国际关系' },
  { id: 'eco', name: '宏观经济' }
];

export const dashboards = [
  {
    id: 1,
    domainId: 'ir',
    title: '大国互动关系网络图',
    type: 'graph',
    description: '展示主要政治实体间的互动强度与阵营分布。',
    chartData: {
      domainsData: {}
    }
  },
  {
      id: 2,
      domainId: 'ir',
      title: '外交核心议题演变图',
      type: 'themeRiver',
      description: '展示过去 12 个月内，国际关注焦点（如气候、冲突、贸易）的热度流动与变迁历史。',
      chartData: [
          ['2024/03', 45, '气候变化'], ['2024/04', 40, '气候变化'], ['2024/05', 55, '气候变化'], ['2024/06', 70, '气候变化'], ['2024/07', 65, '气候变化'], ['2024/08', 50, '气候变化'], ['2024/09', 80, '气候变化'], ['2024/10', 90, '气候变化'], ['2024/11', 110, '气候变化'], ['2024/12', 100, '气候变化'], ['2025/01', 85, '气候变化'], ['2025/02', 95, '气候变化'],
          ['2024/03', 80, '中美贸易'], ['2024/04', 75, '中美贸易'], ['2024/05', 85, '中美贸易'], ['2024/06', 90, '中美贸易'], ['2024/07', 100, '中美贸易'], ['2024/08', 110, '中美贸易'], ['2024/09', 105, '中美贸易'], ['2024/10', 120, '中美贸易'], ['2024/11', 115, '中美贸易'], ['2024/12', 130, '中美贸易'], ['2025/01', 140, '中美贸易'], ['2025/02', 135, '中美贸易'],
          ['2024/03', 120, '俄乌冲突'], ['2024/04', 130, '俄乌冲突'], ['2024/05', 110, '俄乌冲突'], ['2024/06', 100, '俄乌冲突'], ['2024/07', 90, '俄乌冲突'], ['2024/08', 95, '俄乌冲突'], ['2024/09', 85, '俄乌冲突'], ['2024/10', 80, '俄乌冲突'], ['2024/11', 75, '俄乌冲突'], ['2024/12', 70, '俄乌冲突'], ['2025/01', 65, '俄乌冲突'], ['2025/02', 60, '俄乌冲突'],
          ['2024/03', 30, '全球供应链'], ['2024/04', 35, '全球供应链'], ['2024/05', 40, '全球供应链'], ['2024/06', 45, '全球供应链'], ['2024/07', 60, '全球供应链'], ['2024/08', 75, '全球供应链'], ['2024/09', 90, '全球供应链'], ['2024/10', 85, '全球供应链'], ['2024/11', 80, '全球供应链'], ['2024/12', 95, '全球供应链'], ['2025/01', 100, '全球供应链'], ['2025/02', 110, '全球供应链'],
          ['2024/03', 50, '南海局势'], ['2024/04', 45, '南海局势'], ['2024/05', 60, '南海局势'], ['2024/06', 55, '南海局势'], ['2024/07', 70, '南海局势'], ['2024/08', 85, '南海局势'], ['2024/09', 75, '南海局势'], ['2024/10', 65, '南海局势'], ['2024/11', 80, '南海局势'], ['2024/12', 90, '南海局势'], ['2025/01', 95, '南海局势'], ['2025/02', 100, '南海局势']
      ]
  },
  {
      id: 3,
      domainId: 'eco',
      title: '“穿透式”经济政策关键词动态赛跑图',
      type: 'bar-racing',
      description: '动态追踪政策重心变迁，支持点击穿透查看文献摘要及行业深度过滤。',
      chartData: {
          colors: {
              '新质生产力': '#00E5FF', '低空经济': '#FF00FF', '跨境电商': '#FFD700',
              '半导体': '#FF3366', '关税': '#F59E0B', '碳中和': '#10B981',
              '人工智能': '#8B5CF6', '房地产': '#64748B', '平台经济': '#14B8A6',
              '供应链重组': '#F43F5E'
          },
          industries: ['全行业', '制造业', '科技金融', '绿色能源'],
          timeline: ['2023-Q1', '2023-Q2', '2023-Q3', '2023-Q4', '2024-Q1', '2024-Q2', '2024-Q3', '2024-Q4'],
          data: [
              // 2023-Q1
              [
                  { name: '人工智能', value: 1500, industry: '科技金融', rankChange: '+2', snippets: '《智库前瞻》：AI 正在重塑金融风控体系，大模型应用进入深水区。' },
                  { name: '新质生产力', value: 950, industry: '制造业', rankChange: 'NEW', snippets: '政策导向：聚焦颠覆性技术创新，培育经济增长新动能。' },
                  { name: '半导体', value: 1050, industry: '制造业', rankChange: '-1', snippets: '行业研报：国产替代加速，成熟制程产能持续扩张。' },
                  { name: '低空经济', value: 500, industry: '制造业', rankChange: '+5', snippets: '交通部：探索支线物流无人机应用，放开低空空域管理。' }
              ],
              // 2023-Q2
              [
                  { name: '人工智能', value: 1650, industry: '科技金融', rankChange: '0', snippets: '生成式 AI 监管法案出台，明确模型备案制要求。' },
                  { name: '新质生产力', value: 1150, industry: '制造业', rankChange: '0', snippets: '传统制造转型升级，数字化车间渗透率突破 30%。' },
                  { name: '半导体', value: 1000, industry: '制造业', rankChange: '0', snippets: '全球供应链震荡，车规级芯片需求出现结构性紧缺。' },
                  { name: '低空经济', value: 650, industry: '制造业', rankChange: '0', snippets: '多地发布低空经济产业规划，eVTOL 适航审定取得突破。' }
              ],
              // 2023-Q3
              [
                  { name: '人工智能', value: 1800, industry: '科技金融', rankChange: '0', snippets: 'AI 协同办公软件普及，知识工人生产力大幅提升。' },
                  { name: '新质生产力', value: 1350, industry: '制造业', rankChange: '0', snippets: '向“绿”而行：绿色工厂成为评价制造业高质量发展核心指标。' },
                  { name: '低空经济', value: 800, industry: '制造业', rankChange: '+1', snippets: '顺丰、美团低空配送常态化运行，城际货运成本降低 20%。' },
                  { name: '跨境电商', value: 850, industry: '科技金融', rankChange: 'NEW', snippets: '全托管模式横扫全球，供应链柔性化程度决定出海成败。' }
              ],
              // 2023-Q4
              [
                  { name: '新质生产力', value: 1900, industry: '制造业', rankChange: '+1', snippets: '中央经济工作会议：以科技创新引领现代化产业体系建设。' },
                  { name: '人工智能', value: 1850, industry: '科技金融', rankChange: '-1', snippets: '算力租赁市场火爆，液冷智算中心成为基建新标配。' },
                  { name: '低空经济', value: 1050, industry: '制造业', rankChange: '0', snippets: '民航局：加快公共服务类无人机操作规范，提升低空治理能力。' },
                  { name: '关税', value: 900, industry: '制造业', rankChange: 'NEW', snippets: '外部环境复杂化：针对特定行业的人为关税壁垒风险上升。' }
              ],
              // 2024-Q1
              [
                  { name: '新质生产力', value: 2200, industry: '制造业', rankChange: '0', snippets: '新质生产力写入政府工作报告，成为年度经济热词首位。' },
                  { name: '人工智能', value: 1950, industry: '科技金融', rankChange: '0', snippets: 'Sora 发布引发视频生成大模型热潮，影视、广告行业面临变革。' },
                  { name: '低空经济', value: 1300, industry: '制造业', rankChange: '0', snippets: '“低空经济”首次写入政府工作报告，产业元年正式开启。' },
                  { name: '碳中和', value: 850, industry: '绿色能源', rankChange: 'NEW', snippets: '碳排放权交易市场范围扩容，铝、建材行业拟纳入。' }
              ],
              // 2024-Q2
              [
                  { name: '新质生产力', value: 2450, industry: '制造业', rankChange: '0', snippets: '工业母机及关键基础软件国产化取得里程碑进展。' },
                  { name: '人工智能', value: 2050, industry: '科技金融', rankChange: '0', snippets: '端侧 AI 手机、AI PC 连发，模型轻量化成为技术争夺点。' },
                  { name: '低空经济', value: 1550, industry: '制造业', rankChange: '0', snippets: '空域改革推进：120 米以下空域逐步开放分类申请。' },
                  { name: '出海', value: 950, industry: '全行业', rankChange: 'NEW', snippets: '品牌出海 2.0：从商品输出转向品牌、技术与标准输出。' }
              ],
              // 2024-Q3
              [
                  { name: '新质生产力', value: 2600, industry: '制造业', rankChange: '0', snippets: '二十届三中全会：健全因地制宜发展新质生产力体制机制。' },
                  { name: '低空经济', value: 1800, industry: '制造业', rankChange: '+1', snippets: '低空航路网规划出台，立体交通从科幻进入现实。' },
                  { name: '人工智能', value: 2100, industry: '科技金融', rankChange: '-1', snippets: '具身智能突破：人形机器人进入工厂实操测评阶段。' },
                  { name: '碳中和', value: 1100, industry: '绿色能源', rankChange: '+2', snippets: '氢能产业链成本大幅下行，重卡长途运输商业化开启。' }
              ],
              // 2024-Q4
              [
                  { name: '新质生产力', value: 2850, industry: '制造业', rankChange: '0', snippets: '现代化产业体系骨干架构形成，新兴产业占比提升。' },
                  { name: '低空经济', value: 2100, industry: '制造业', rankChange: '0', snippets: '全国低空飞行监管服务平台上线，实现“一站式”审批。' },
                  { name: '人工智能', value: 2150, industry: '科技金融', rankChange: '0', snippets: 'AGI 路径探讨激增：模型自演化技术引起广泛学术关注。' },
                  { name: '关税', value: 1200, industry: '制造业', rankChange: '+3', snippets: '警惕全球贸易保护势力，加强供应链弹性应对外部扰动。' }
              ]
          ]
      }
  },
  {
      id: 4,
      domainId: 'eco',
      title: '“认知温差”中英文献经济预期对比图',
      type: 'bi-directional',
      description: '对比分析中英文文献对同一议题的关注差异，通过色彩深度映射情感温差。',
      chartData: {
          filters: ['全行业', '半导体', '新能源', '供应链'],
          categories: ['Supply Chain / 供应链', 'Currency / 汇率波动', 'Inflation / 通胀压力', 'Energy Security / 能源安全', 'AI Regulation / AI 监管', 'Overcapacity / 产能过剩', 'Trade Barriers / 贸易壁垒'],
          chinese: [
              { value: 850, sentiment: 0.8, industry: '供应链', viewpoint: '国内专家：强调“自主可控”与“备份策略”，认为安全是发展的前提。' },
              { value: 620, sentiment: 0.6, industry: '全行业', viewpoint: '官方解读：人民币汇率在合理区间双向波动，基本面稳健。' },
              { value: 500, sentiment: 0.7, industry: '全行业', viewpoint: '官媒观点：通胀温和，政策工具充足，重在激发内需。' },
              { value: 750, sentiment: 0.6, industry: '新能源', viewpoint: '学术前沿：推动油气并举，加速风光电消纳，确保民生用能。' },
              { value: 910, sentiment: 0.9, industry: '全行业', viewpoint: '主流共识：AI 是新一轮科技革命的核心，需统筹发展与风险。' },
              { value: 450, sentiment: 0.7, industry: '半导体', viewpoint: '行业协会：当前是结构性调整，并非恶性竞争，应加强国际协作。' },
              { value: 880, sentiment: 0.3, industry: '全行业', viewpoint: '外交立场：反对针对性的投资限制，主张全球贸易自由化。' }
          ],
          english: [
              { value: 980, sentiment: 0.4, industry: '供应链', viewpoint: '境外智库：推进“去风险” (De-risking)，将核心环节移向所谓“盟友国家”。' },
              { value: 550, sentiment: 0.4, industry: '全行业', viewpoint: '投行研报：关注美元加息背景下的利差压力，持偏审慎及对冲态势。' },
              { value: 850, sentiment: 0.2, industry: '全行业', viewpoint: '外媒头条：担忧高利率环境持续，警惕长期滞胀风险。' },
              { value: 680, sentiment: 0.3, industry: '新能源', viewpoint: '国际能源署：中短期内传统能源进口依赖依然是欧洲主要焦虑点。' },
              { value: 850, sentiment: 0.3, industry: '全行业', viewpoint: '欧美官方：加强安全管控与伦理立法，优先防范深度伪造风险。' },
              { value: 920, sentiment: 0.1, industry: '半导体', viewpoint: '西方政论：持续渲染“Overcapacity” (产能过剩) 叙事，准备反倾销手段。' },
              { value: 700, sentiment: 0.8, industry: '全行业', viewpoint: '战略分析：关税是保护本土产业就业、限制技术扩散的有效筹码。' }
          ]
      }
  }
];

export const refreshNetworkGraphData = async () => {
  try {
    const res = await getNetworkGraphData(0, '');
    if (res && res.data) {
      const networkData = res.data;
      const targetDashboard = dashboards.find((item) => item.id === 1);
      if (targetDashboard && networkData.domainsData) {
        targetDashboard.chartData = { domainsData: networkData.domainsData };
      }
      return networkData;
    }
  } catch (err) {
    console.error('大国互动关系网络图获取失败:', err);
    return null;
  }
};
