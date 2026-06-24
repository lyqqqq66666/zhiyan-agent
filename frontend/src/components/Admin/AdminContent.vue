<template>
  <div class="content-container">
    <div class="stats-row">
      <el-card shadow="hover" class="stat-card" v-for="(stat, index) in stats" :key="index">
        <div class="stat-content">
          <div class="stat-icon-wrapper" :style="{ backgroundColor: stat.bgColor }">
            <img :src="stat.icon" alt="icon" style="width: 32px; height: 32px;">
          </div>
          <div class="stat-info">
            <div class="stat-label">{{ stat.label }}</div>
            <div class="stat-value">{{ stat.value }}</div>
          </div>
        </div>
      </el-card>
    </div>

    <el-row :gutter="24" class="panels-row">
      <el-col :span="12">
        <el-card shadow="hover" class="timeline-panel">
          <template #header>
            <div class="panel-header">系统通知</div>
          </template>
          <el-timeline>
            <el-timeline-item
              v-for="(note, index) in notifications"
              :key="index"
              type="primary"
              placement="top"
            >
              <div class="timeline-title blue-text">
                {{ note.title }}
                <span>{{ note.time }}</span>
              </div>
              <div class="timeline-desc blue-bg">{{ note.desc }}</div>
            </el-timeline-item>
          </el-timeline>
        </el-card>
      </el-col>

      <el-col :span="12">
        <el-card shadow="hover" class="timeline-panel">
          <template #header>
            <div class="panel-header">违规文章提醒</div>
          </template>
          <el-timeline>
            <el-timeline-item
              v-for="(alert, index) in violationAlerts"
              :key="index"
              color="#e6a23c"
              placement="top"
            >
              <div class="timeline-title yellow-text">
                {{ alert.title }}
                <span>{{ alert.time }}</span>
              </div>
              <div class="timeline-desc yellow-bg">
                {{ alert.desc }} <el-link type="primary" :underline="false">请二次核验</el-link>
              </div>
            </el-timeline-item>
          </el-timeline>
          <div class="no-more">没有更多了</div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getStatistics } from '@/api/SecondApi/admin'

// 引入图标
import article from '@/assets/Admin/文章.svg'
import activeUser from '@/assets/Admin/活跃用户.svg'
import users from '@/assets/Admin/总用户.svg'
import chart from '@/assets/Admin/图表-饼图.svg'
import report from '@/assets/Admin/报告.svg'

const stats = ref([
  { label: '文章总数', value: '0', bgColor: '#ffb3ff', icon: article },
  { label: '当前活跃用户', value: '0', bgColor: '#69e388', icon: activeUser },
  { label: '总用户', value: '0', bgColor: '#6b8ce6', icon: users },
  { label: '公开可视化图表总数', value: '0', bgColor: '#ffaa55', icon: chart },
  { label: '生成可视化图表总数', value: '0', bgColor: '#ff6688', icon: report },
  { label: '生成报告总数', value: '0', bgColor: '#65c1ff', icon: report },
])

// 获取统计数据
const fetchStatistics = async () => {
  try {
    const response = await getStatistics()
    if (response.code === 200) {
      const data = response.data
      stats.value = [
        { label: '文章总数', value: data.total_articles, bgColor: '#ffb3ff', icon: article },
        { label: '当前活跃用户', value: data.active_users, bgColor: '#69e388', icon: activeUser },
        { label: '总用户', value: data.total_users, bgColor: '#6b8ce6', icon: users },
        { label: '公开可视化图表总数', value: data.public_visualizations, bgColor: '#ffaa55', icon: chart },
        { label: '生成可视化图表总数', value: data.total_visualizations, bgColor: '#ff6688', icon: report },
        { label: '生成报告总数', value: data.total_reports, bgColor: '#ff6688', icon: report },
      ]
    }
  } catch (error) {
    console.error('获取统计数据失败:', error)
  }
}

// 组件挂载时获取统计数据
onMounted(() => {
  fetchStatistics()
})

const notifications = ref([
  { title: '系统负载', time: '2026-3-15 17:54', desc: '检测到当前系统负载为高，请注意调整用户登入数量' },
  { title: '用户注册', time: '2026-3-15 17:22', desc: '用户23212完成注册' },
  { title: '文章定时爬取', time: '2026-3-15 04:00', desc: '已按照设定时间(4:00)完成每日文章自动爬取' },
  { title: '示例通知', time: '示例时间', desc: '示例通知详细内容' },
  { title: '示例通知', time: '示例时间', desc: '示例通知详细内容' },
])

const violationAlerts = ref([
  { title: '用户1', time: '2026-3-15 17:54', desc: '系统检测到文章xxxx疑似含xxxxxxxx内容，' },
  { title: '用户2', time: '2026-3-15 17:54', desc: '系统检测到文章xxxx疑似含xxxxxxxx内容，' },
  { title: '用户3', time: '2026-3-15 17:54', desc: '系统检测到文章xxxx疑似含xxxxxxxx内容，' },
])
</script>

<style scoped>
.content-container {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

/* 顶部统计卡片 */
.stats-row {
  display: flex;
  gap: 20px;
}
.stat-card {
  flex: 1;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
}
:deep(.stat-card .el-card__body) {
  padding: 10px;
  width: 200px;
}
.stat-content {
  display: flex;
  align-items: center;
}
.stat-icon-wrapper {
  width: 56px;
  height: 56px;
  border-radius: 10px;
  margin-right: 10px;
  display: flex;
  justify-content: center;
  align-items: center;
}
.stat-label {
  font-size: 15px;
  width: 100px;
  color: #606266;
  font-weight: bold;
}
.stat-value {
  font-size: 20px;
  color: #303133;
}

/* 底部面板区域 */
.panels-row {
  display: flex;
}
.timeline-panel {
  border-radius: 10px;
  height: 100%;
}
.panel-header {
  font-size: 16px;
  font-weight: bold;
  color: #303133;
  display: flex;
  align-items: center;
  gap: 8px;
}

/* 覆盖 Element Plus Timeline 样式以匹配设计稿 */
:deep(.el-timeline-item__timestamp) {
  position: relative;
  margin-top: 0;
  font-size: 12px;
}
.timeline-title {
  font-size: 14px;
  font-weight: 500;
  margin-bottom: 8px;
  display: inline-block;
}
.timeline-title span {
  color: #909399;
  margin-left: 10px;
}
.blue-text { color: #409eff; }
.yellow-text { color: #e6a23c; }

.timeline-desc {
  padding: 10px 14px;
  border-radius: 6px;
  font-size: 13px;
  color: #606266;
  display: inline-block;
  line-height: 1.5;
  width: 90%;
}
.blue-bg { background: #ecf5ff; }
.yellow-bg { background: #fdf6ec; }

.no-more {
  text-align: center;
  color: #909399;
  font-size: 13px;
  margin-top: 20px;
}
</style>
