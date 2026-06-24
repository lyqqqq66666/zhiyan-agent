<template>
  <header class="workspace-header">
    <div class="header-left">
      <div class="brand-block">
        <span class="agent-mark">研</span>
        <div>
          <strong>知砚 Agent</strong>
          <p>搜 · 读 · 析 · 写</p>
        </div>
      </div>
    </div>

    <div class="header-center">
      <h1 class="workspace-title">持续研究工作台</h1>
    </div>

    <div class="header-right">
      <span class="status-chip">{{ sessionStatus }}</span>
    </div>
  </header>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    sessionStatus?: string
  }>(),
  {
    sessionStatus: '研究中',
  },
)
</script>

<style scoped>
.workspace-header {
  display: grid;
  grid-template-columns: minmax(280px, 360px) minmax(0, 1fr) auto;
  align-items: center;
  gap: 18px;
  padding: 14px 18px;
  border-bottom: 1px solid rgba(211, 223, 240, 0.9);
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(12px);
}

.header-left,
.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.header-center {
  text-align: center;
  min-width: 0;
}

.brand-block {
  display: flex;
  align-items: center;
  gap: 10px;
}

.brand-block strong {
  display: block;
  font-size: 18px;
  color: #1b2a44;
  letter-spacing: 0.02em;
}

.brand-block p {
  margin: 3px 0 0;
  color: #5e78a1;
  font-size: 13px;
  font-weight: 600;
}

.agent-mark {
  width: 42px;
  height: 42px;
  border-radius: 12px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(180deg, #0e5be0 0%, #1d7cf3 100%);
  color: #ffffff;
  font-weight: 800;
  font-size: 22px;
}

.workspace-title {
  margin: 0;
  color: #12233f;
  font-size: 18px;
  font-weight: 800;
  text-align: center;
}

.header-right {
  justify-content: flex-end;
  justify-self: end;
}

.status-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 12px;
  border-radius: 999px;
  border: 1px solid #dce8f8;
  color: #1f6f2a;
  background: #ffffff;
  font-size: 12px;
  font-weight: 700;
}

.status-chip::before {
  content: '';
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: #59c36a;
}

@media (max-width: 1100px) {
  .workspace-header {
    grid-template-columns: 1fr;
  }

  .header-left,
  .header-right {
    justify-content: center;
  }
}
</style>
