<template>
  <div class="about-zhiyan-layout">
    <el-container class="main-container">
      <el-header class="header-area">
        <HeaderBar />
      </el-header>

      <el-container class="content-container">
        <el-aside width="240px" class="sidebar">
          <div class="menu-card">
            <div class="sidebar-title">
              <p class="eyebrow">About Zhiyan</p>
              <h2>关于知砚</h2>
            </div>
            <el-menu
              :default-active="activeSection"
              class="custom-menu"
              @select="handleSelect"
            >
              <el-menu-item index="manual">
                <el-icon><Document /></el-icon>
                <span>使用说明</span>
              </el-menu-item>
              <el-menu-item index="cases">
                <el-icon><VideoPlay /></el-icon>
                <span>案例展示</span>
              </el-menu-item>
              <el-menu-item index="team">
                <el-icon><UserFilled /></el-icon>
                <span>团队概况</span>
              </el-menu-item>
            </el-menu>
          </div>
        </el-aside>

        <el-main class="main-content">
          <div class="main-scroll-panel">
          <div v-show="activeSection === 'manual'" class="content-card">
            <section class="intro-section">
              <div class="intro-copy">
                <p class="section-tag">平台简介</p>
                <h1>知砚平台使用说明</h1>
                <p
                  v-for="paragraph in aboutIntroParagraphs"
                  :key="paragraph"
                  class="intro-paragraph"
                >
                  {{ paragraph }}
                </p>
              </div>
              <div class="intro-panel">
                <div class="intro-panel-head">
                  <span class="panel-label">研究支持闭环</span>
                  <strong>低门槛 · 智能化 · 一体化</strong>
                </div>
                <div class="panel-metrics">
                  <div class="metric-item">
                    <span class="metric-number">5</span>
                    <span class="metric-label">核心功能模块</span>
                  </div>
                  <div class="metric-item">
                    <span class="metric-number">4</span>
                    <span class="metric-label">推荐研究步骤</span>
                  </div>
                  <div class="metric-item">
                    <span class="metric-number">1</span>
                    <span class="metric-label">完整科研工作流</span>
                  </div>
                </div>
              </div>
            </section>

            <section class="feature-section">
              <div class="section-heading">
                <h2>核心能力概览</h2>
              </div>
              <div class="feature-grid">
                <article v-for="feature in aboutFeatures" :key="feature.title" class="feature-card">
                  <div class="feature-badge">{{ feature.title }}</div>
                  <p class="feature-description">{{ feature.description }}</p>
                  <span class="feature-scenario">{{ feature.scenario }}</span>
                </article>
              </div>
            </section>

            <section class="workflow-section">
              <div class="section-heading">
                <h2>推荐使用流程</h2>
                <p>完成“采集 → 整理 → 分析 → 输出”的研究闭环。</p>
              </div>
              <div class="workflow-grid">
                <article v-for="step in aboutWorkflow" :key="step.title" class="workflow-card">
                  <h3>{{ step.title }}</h3>
                  <p>{{ step.description }}</p>
                </article>
              </div>
            </section>

            <section
              v-for="module in aboutModules"
              :key="module.key"
              class="module-section"
            >
              <div class="section-heading">
                <h2>{{ module.title }}</h2>
                <p>{{ module.summary }}</p>
              </div>
              <div class="module-gallery">
                <article
                  v-for="shot in module.screenshots"
                  :key="`${module.key}-${shot.title}`"
                  class="shot-card"
                  @click="openImagePreview(shot.image, shot.title)"
                >
                  <img :src="shot.image" :alt="shot.title" class="shot-image" />
                  <div class="shot-body">
                    <h3>{{ shot.title }}</h3>
                    <p>{{ shot.description }}</p>
                  </div>
                </article>
              </div>
            </section>
          </div>

          <div v-show="activeSection === 'cases'" class="content-card">
            <section class="section-heading case-head">
              <div>
                <p class="section-tag">案例展示</p>
                <h1>案例视频展示区</h1>
              </div>
            </section>

            <article v-for="item in aboutCases" :key="item.title" class="case-card">
              <div class="video-shell">
                <video
                  v-if="item.videoUrl"
                  class="case-video"
                  :src="item.videoUrl"
                  :poster="item.coverUrl"
                  controls
                  preload="metadata"
                />
                <div v-else class="video-placeholder">
                  <el-icon><VideoPlay /></el-icon>
                  <h3>视频待上传</h3>
                  <p>补充可访问的视频链接后即可在此直接展示。</p>
                </div>
              </div>

              <div class="case-body">
                <h2>{{ item.title }}</h2>
                <p class="case-description">{{ item.description }}</p>
                <div v-if="item.highlights.length" class="highlight-list">
                  <div v-for="point in item.highlights" :key="point" class="highlight-item">
                    {{ point }}
                  </div>
                </div>
                <div v-if="item.biliUrl" class="case-actions">
                  <a
                    :href="item.biliUrl"
                    target="_blank"
                    rel="noreferrer"
                    class="action-link primary"
                  >
                    查看 B站视频
                  </a>
                </div>
              </div>
            </article>
          </div>

          <div v-show="activeSection === 'team'" class="content-card">
            <section class="section-heading team-head">
              <div>
                <p class="section-tag">团队概况</p>
                <h1>知砚项目团队</h1>
                <p>按照团队发展阶段与国际合作成员进行展示。</p>
              </div>
            </section>

            <section class="advisor-section">
              <article class="lead-card advisor-card">
                <span class="lead-label">指导老师</span>
                <strong>{{ teamLeads.advisor }}</strong>
              </article>
            </section>

            <section class="lead-grid">
              <article class="lead-card leader-card">
                <div class="lead-avatar" v-if="teamLeads.leaderPhotoUrl">
                  <img :src="teamLeads.leaderPhotoUrl" :alt="teamLeads.leader" />
                </div>
                <div class="lead-content">
                  <span class="lead-label">负责人</span>
                  <strong>{{ teamLeads.leader }}</strong>
                </div>
              </article>
              <article class="lead-card team-brief-card">
                <span class="lead-label">团队说明</span>
                <strong>阶段化协同推进</strong>
                <p>团队按阶段扩展，并持续引入跨国合作成员参与平台建设与案例共创。</p>
              </article>
            </section>

            <section class="phase-section">
              <article v-for="phase in teamPhases" :key="phase.phase" class="phase-card">
                <div class="phase-header">
                  <div>
                    <h2>{{ phase.phase }}</h2>
                    <p>{{ phase.period }}</p>
                  </div>
                  <span class="member-count">{{ phase.members.length }} 位成员</span>
                </div>
                <div class="member-grid">
                  <div v-for="member in phase.members" :key="`${phase.phase}-${member.name}`" class="member-card">
                    <div class="member-avatar photo-avatar" v-if="member.photoUrl">
                      <img :src="member.photoUrl" :alt="member.name" />
                    </div>
                    <div v-else class="member-avatar">{{ member.name.slice(0, 1) }}</div>
                    <div class="member-meta">
                      <strong>{{ member.name }}</strong>
                    </div>
                  </div>
                </div>
              </article>
            </section>

            <section class="international-section">
              <div class="section-heading">
                <h2>跨国团队成员（泰国）</h2>
                <p>支持和其他成员一样使用 COS 图片链接展示头像与简介。</p>
              </div>
              <div class="member-grid">
                <div v-for="member in internationalTeam" :key="member.name" class="member-card international">
                  <div class="member-avatar photo-avatar" v-if="member.photoUrl">
                    <img :src="member.photoUrl" :alt="member.name" />
                  </div>
                  <div v-else class="member-avatar">{{ member.name.slice(0, 1) }}</div>
                  <div class="member-meta">
                    <strong>{{ member.name }}</strong>
                    <span>{{ member.note }}</span>
                  </div>
                  <span class="country-badge">国际合作</span>
                </div>
              </div>
            </section>
          </div>
          </div>
        </el-main>
      </el-container>
    </el-container>

    <el-dialog
      v-model="previewVisible"
      class="image-preview-dialog"
      width="min(1180px, 92vw)"
      append-to-body
      :show-close="true"
    >
      <template #header>
        <div class="preview-header">{{ previewTitle }}</div>
      </template>
      <img v-if="previewImage" :src="previewImage" :alt="previewTitle" class="preview-image" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { Document, UserFilled, VideoPlay } from '@element-plus/icons-vue'
import HeaderBar from '@/components/HeaderBar.vue'
import {
  aboutCases,
  aboutFeatures,
  aboutIntroParagraphs,
  aboutModules,
  aboutWorkflow,
  internationalTeam,
  teamLeads,
  teamPhases,
} from '@/data/aboutZhiyan'

const activeSection = ref('manual')
const previewVisible = ref(false)
const previewImage = ref('')
const previewTitle = ref('')

const handleSelect = (index: string) => {
  activeSection.value = index
}

const openImagePreview = (image: string, title: string) => {
  previewImage.value = image
  previewTitle.value = title
  previewVisible.value = true
}
</script>

<style scoped lang="scss">
.about-zhiyan-layout {
  width: 100vw;
  min-height: 100vh;
  background:
    radial-gradient(circle at top center, rgba(222, 236, 255, 0.92) 0%, rgba(240, 246, 255, 0.96) 34%, #f6f8fc 100%);
  padding-bottom: 40px;
  box-sizing: border-box;
}

.header-area {
  padding: 0;
  height: auto;
  min-height: 60px;
  background: transparent;
}

.content-container {
  max-width: 1420px;
  width: 90%;
  margin: 40px auto;
  padding: 0;
  gap: 30px;
  min-height: calc(100vh - 120px);
  align-items: flex-start;
  display: flex;
  overflow: hidden;
}

.sidebar {
  background: transparent;
  flex-shrink: 0;
  position: sticky;
  top: 24px;
  align-self: flex-start;
}

.menu-card,
.content-card {
  background: rgba(255, 255, 255, 0.72);
  backdrop-filter: blur(18px);
  border-radius: 18px;
  border: 1px solid rgba(255, 255, 255, 0.95);
  box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
}

.menu-card {
  padding: 20px 0 16px;
  min-height: 420px;
}

.sidebar-title {
  padding: 0 20px 18px;

  .eyebrow {
    margin: 0 0 8px;
    font-size: 12px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #7a8baa;
  }

  h2 {
    margin: 0;
    font-size: 24px;
    color: #1e293b;
  }
}

.custom-menu {
  border-right: none;
  background: transparent;

  .el-menu-item {
    margin: 8px 16px;
    border-radius: 10px;
    height: 52px;
    line-height: 52px;
    color: #475569;
    transition: all 0.25s ease;

    &:hover {
      background: rgba(255, 255, 255, 0.95);
      color: #2563eb;
    }

    &.is-active {
      background: linear-gradient(135deg, rgba(255, 255, 255, 0.98), rgba(231, 240, 255, 0.96));
      color: #2563eb;
      font-weight: 600;
      box-shadow: 0 6px 18px rgba(37, 99, 235, 0.08);
    }

    .el-icon {
      margin-right: 12px;
      font-size: 18px;
    }
  }
}

.main-content {
  padding: 0;
  overflow: hidden;
  flex-grow: 1;
  align-self: stretch;
}

.main-scroll-panel {
  max-height: calc(100vh - 140px);
  overflow-y: auto;
  padding-right: 4px;

  &::-webkit-scrollbar {
    width: 8px;
  }

  &::-webkit-scrollbar-thumb {
    background: rgba(148, 163, 184, 0.6);
    border-radius: 999px;
  }

  &::-webkit-scrollbar-track {
    background: transparent;
  }
}

.content-card {
  padding: 40px;
}

.intro-section {
  display: grid;
  grid-template-columns: minmax(0, 1.4fr) minmax(280px, 0.8fr);
  gap: 28px;
  align-items: stretch;
}

.section-tag {
  margin: 0 0 10px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.12em;
  color: #5b7dbb;
  text-transform: uppercase;
}

.intro-copy {
  h1 {
    margin: 0 0 16px;
    font-size: 34px;
    line-height: 1.15;
    color: #0f172a;
  }
}

.intro-paragraph {
  margin: 0 0 12px;
  font-size: 15px;
  line-height: 1.85;
  color: #475569;
}

.intro-panel {
  padding: 26px;
  border-radius: 18px;
  background: linear-gradient(160deg, #1f4db8 0%, #2a6fdf 58%, #79aef8 100%);
  color: #f8fbff;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 100%;
}

.intro-panel-head {
  display: flex;
  flex-direction: column;
  gap: 8px;

  .panel-label {
    font-size: 12px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: rgba(255, 255, 255, 0.72);
  }

  strong {
    font-size: 22px;
    line-height: 1.4;
  }
}

.panel-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  margin-top: 24px;
}

.metric-item {
  padding: 14px 12px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(255, 255, 255, 0.16);
}

.metric-number {
  display: block;
  font-size: 26px;
  font-weight: 700;
}

.metric-label {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.5;
  color: rgba(255, 255, 255, 0.82);
}

.feature-section,
.workflow-section,
.module-section,
.international-section,
.phase-section,
.lead-grid,
.case-card,
.team-head,
.case-head {
  margin-top: 34px;
}

.section-heading {
  margin-bottom: 18px;

  h2,
  h1 {
    margin: 0 0 10px;
    color: #0f172a;
  }

  p {
    margin: 0;
    font-size: 14px;
    line-height: 1.8;
    color: #64748b;
  }
}

.feature-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 16px;
}

.feature-card {
  min-height: 180px;
  padding: 20px;
  border-radius: 16px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.96), rgba(239, 245, 255, 0.95));
  border: 1px solid rgba(198, 215, 244, 0.75);

  .feature-badge {
    display: inline-flex;
    padding: 6px 12px;
    border-radius: 999px;
    background: rgba(37, 99, 235, 0.1);
    color: #1d4ed8;
    font-size: 13px;
    font-weight: 700;
  }
}

.feature-description {
  margin: 16px 0 18px;
  color: #334155;
  line-height: 1.8;
  font-size: 14px;
}

.feature-scenario {
  display: block;
  color: #64748b;
  font-size: 13px;
}

.workflow-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.workflow-card {
  padding: 20px;
  border-radius: 16px;
  background: #fff;
  border: 1px solid rgba(221, 229, 243, 0.9);
  box-shadow: 0 8px 20px rgba(30, 41, 59, 0.03);

  h3 {
    margin: 0 0 10px;
    font-size: 17px;
    color: #0f172a;
  }

  p {
    margin: 0;
    font-size: 14px;
    line-height: 1.75;
    color: #64748b;
  }
}

.module-gallery {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
}

.shot-card {
  overflow: hidden;
  border-radius: 18px;
  background: #fff;
  border: 1px solid rgba(221, 229, 243, 0.94);
  box-shadow: 0 10px 26px rgba(15, 23, 42, 0.04);
  cursor: zoom-in;
}

.shot-image {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  background: #e5edf8;
}

.shot-body {
  padding: 18px 18px 20px;

  h3 {
    margin: 0 0 8px;
    color: #0f172a;
    font-size: 17px;
  }

  p {
    margin: 0;
    font-size: 14px;
    line-height: 1.8;
    color: #64748b;
  }
}

.case-head,
.team-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 20px;
}

.case-card {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(300px, 0.9fr);
  gap: 28px;
  align-items: stretch;
}

.video-shell {
  min-height: 420px;
  border-radius: 22px;
  background: #0f172a;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.case-video {
  width: 100%;
  height: 100%;
  object-fit: contain;
  background: #000;
}

.video-placeholder {
  padding: 36px;
  text-align: center;
  color: #eef5ff;

  .el-icon {
    font-size: 52px;
    margin-bottom: 18px;
  }

  h3 {
    margin: 0 0 12px;
    font-size: 28px;
  }

  p {
    margin: 0;
    line-height: 1.8;
    color: rgba(238, 245, 255, 0.86);
  }
}

.case-body {
  padding: 8px 0;

  h2 {
    margin: 0 0 14px;
    color: #0f172a;
    font-size: 28px;
  }
}

.case-description {
  margin: 0 0 18px;
  color: #475569;
  font-size: 15px;
  line-height: 1.85;
}

.highlight-list {
  display: grid;
  gap: 12px;
}

.highlight-item {
  padding: 14px 16px;
  border-radius: 14px;
  background: rgba(238, 245, 255, 0.9);
  color: #32507d;
  border: 1px solid rgba(204, 221, 246, 0.85);
}

.case-actions {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  margin-top: 24px;
}

.action-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 42px;
  padding: 0 18px;
  border-radius: 999px;
  font-size: 14px;
  text-decoration: none;

  &.primary {
    background: #2563eb;
    color: #fff;
  }

  &.ghost {
    background: rgba(37, 99, 235, 0.07);
    color: #1d4ed8;
  }
}

.lead-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.advisor-section {
  margin-top: 34px;
}

.lead-card {
  padding: 22px 24px;
  border-radius: 18px;
  background: linear-gradient(135deg, #fff, #eef5ff);
  border: 1px solid rgba(207, 221, 244, 0.95);

  strong {
    font-size: 28px;
    color: #0f172a;
  }
}

.lead-label {
  display: block;
  margin-bottom: 10px;
  color: #5b7dbb;
  font-size: 13px;
  font-weight: 700;
}

.advisor-card {
  max-width: 420px;
}

.leader-card {
  display: flex;
  align-items: center;
  gap: 18px;
}

.lead-avatar {
  width: 86px;
  height: 86px;
  border-radius: 50%;
  overflow: hidden;
  flex-shrink: 0;
  border: 4px solid rgba(255, 255, 255, 0.9);
  box-shadow: 0 8px 20px rgba(37, 99, 235, 0.14);

  img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }
}

.lead-content {
  min-width: 0;
}

.team-brief-card {
  p {
    margin: 12px 0 0;
    color: #64748b;
    line-height: 1.8;
  }
}

.phase-section {
  display: grid;
  gap: 18px;
}

.phase-card {
  padding: 24px;
  border-radius: 18px;
  background: #fff;
  border: 1px solid rgba(221, 229, 243, 0.95);
}

.phase-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 14px;
  margin-bottom: 20px;

  h2 {
    margin: 0 0 8px;
    color: #0f172a;
    font-size: 22px;
  }

  p {
    margin: 0;
    color: #64748b;
  }
}

.member-count {
  padding: 7px 12px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.08);
  color: #1d4ed8;
  font-size: 13px;
  font-weight: 600;
}

.member-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.member-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px;
  border-radius: 16px;
  background: rgba(244, 248, 255, 0.9);
  border: 1px solid rgba(214, 226, 246, 0.95);

  &.international {
    background: linear-gradient(135deg, rgba(246, 250, 255, 0.95), rgba(231, 242, 255, 0.95));
  }
}

.member-avatar {
  width: 78px;
  height: 78px;
  border-radius: 50%;
  background: linear-gradient(135deg, #2563eb, #7aaef4);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  font-weight: 700;
  flex-shrink: 0;
}

.photo-avatar {
  overflow: hidden;
  background: #e2e8f0;

  img {
    width: 100%;
    height: 100%;
    display: block;
    object-fit: cover;
  }
}

.member-meta {
  display: flex;
  flex-direction: column;
  gap: 4px;

  strong {
    color: #0f172a;
    font-size: 16px;
  }
}

.country-badge {
  position: absolute;
  top: 12px;
  right: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(14, 165, 233, 0.1);
  color: #0369a1;
  font-size: 12px;
  font-weight: 600;
}

.preview-header {
  font-size: 18px;
  font-weight: 600;
  color: #0f172a;
}

.preview-image {
  display: block;
  width: 100%;
  max-height: 78vh;
  object-fit: contain;
  border-radius: 14px;
}

:deep(.image-preview-dialog .el-dialog) {
  border-radius: 18px;
}

:deep(.image-preview-dialog .el-dialog__body) {
  padding-top: 8px;
}

@media (max-width: 1180px) {
  .intro-section,
  .case-card {
    grid-template-columns: 1fr;
  }

  .feature-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .workflow-grid,
  .module-gallery,
  .lead-grid,
  .member-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .content-container {
    width: calc(100% - 32px);
    margin: 24px auto;
    flex-direction: column;
    overflow: visible;
  }

  .sidebar {
    width: 100%;
    position: static;
  }

  .feature-grid,
  .workflow-grid,
  .module-gallery,
  .lead-grid,
  .member-grid {
    grid-template-columns: 1fr;
  }

  .case-head,
  .team-head,
  .phase-header {
    flex-direction: column;
  }

  .content-card {
    padding: 28px 20px;
  }

  .main-scroll-panel {
    max-height: none;
    overflow: visible;
    padding-right: 0;
  }
}
</style>
