<template>
  <section class="home-agent-entry">
    <div class="entry-top">
      <div class="agent-name">
        <span class="agent-mark">研</span>
        <div>
          <strong>知砚 Agent</strong>
          <p>从一个研究问题开始，进入持续研究工作台，继续完成搜集、精读、分析与写作。</p>
        </div>
      </div>
      <span class="agent-badge">搜 · 读 · 析 · 写</span>
    </div>

    <div class="entry-body">
      <el-input
        v-model="message"
        type="textarea"
        :autosize="{ minRows: 2, maxRows: 3 }"
        resize="none"
        placeholder="试试：帮我找近一年关于中美贸易摩擦的文章，收藏前 10 篇并推荐分析方法"
        @keydown.enter.exact.prevent="openWorkspace()"
      />
      <div class="entry-actions">
        <el-button plain class="ghost-btn" @click="openWorkspace()">
          进入工作台
        </el-button>
        <el-button type="primary" class="send-btn" @click="openWorkspace()">
          开始研究
        </el-button>
      </div>
    </div>

    <div class="quick-actions">
      <el-button
        v-for="item in quickPrompts"
        :key="item.label"
        size="small"
        round
        @click="openWorkspace(item.prompt)"
      >
        {{ item.label }}
      </el-button>
    </div>
  </section>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import router from '@/router'

const message = ref('')

const quickPrompts = [
  { label: '找资料', prompt: '帮我找一批关于区域国别研究的材料' },
  { label: '精读知识库', prompt: '总结我的知识库核心观点，并找出主要争议点' },
  { label: '做数据分析', prompt: '帮我判断这批文本适合做什么数据分析' },
  { label: '生成报告', prompt: '基于已有材料生成一份研究报告提纲' },
]

const openWorkspace = (content = message.value) => {
  const trimmed = content.trim()
  void router.push({
    path: '/workspace',
    query: trimmed ? { q: trimmed } : {},
  })
}
</script>

<style scoped>
.home-agent-entry {
  width: min(760px, calc(100vw - 32px));
  margin-top: 24px;
  padding: 20px;
  border: 1px solid rgba(201, 213, 232, 0.86);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.78);
  box-shadow: 0 18px 44px rgba(31, 41, 55, 0.16);
  backdrop-filter: blur(16px);
}

.entry-top {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.agent-name {
  display: flex;
  gap: 10px;
  min-width: 0;
  color: #1f2937;
}

.agent-name strong {
  display: block;
  font-size: 16px;
  line-height: 1.3;
}

.agent-name p {
  margin: 4px 0 0;
  color: #526070;
  font-size: 13px;
  line-height: 1.5;
}

.agent-mark {
  flex: none;
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: #eaf2ff;
  color: #2563eb;
  font-weight: 800;
}

.agent-badge {
  flex: none;
  border-radius: 999px;
  padding: 5px 10px;
  background: #eef6ff;
  color: #2563eb;
  border: 1px solid #cfe4ff;
  font-size: 12px;
}

.entry-body {
  display: grid;
  gap: 12px;
}

.entry-body :deep(.el-textarea__inner) {
  border-radius: 16px;
  border-color: #d7e2f1;
  box-shadow: none;
  line-height: 1.6;
}

.entry-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.ghost-btn,
.send-btn {
  border-radius: 12px;
  padding: 0 18px;
  font-weight: 700;
}

.quick-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}

.quick-actions :deep(.el-button) {
  margin-left: 0;
  background: rgba(248, 251, 255, 0.9);
}

@media (max-width: 760px) {
  .entry-top,
  .entry-actions {
    flex-direction: column;
  }
}
</style>
