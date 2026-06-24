<template>
  <div class="border" @click="getnews">
    <!-- 仅在 !showSource 时显示收藏图标 -->
    <div v-if="!showSource" class="collection" @click.stop="handlecollect(news.id)">
      <img src="@/assets/书签.svg" alt="" class="collection-size" v-show="!news.is_collected" />
      <img src="@/assets/已收藏.svg" alt="" class="collection-size" v-show="news.is_collected" />
    </div>

    <!-- 在 showSource 为真时显示来源文字 -->
    <div v-else class="source-label">
      {{ news.file_type === 'news' ? '来自收藏' : '来自上传' }}
    </div>

    <div class="title">{{ news.title }}</div>
    <div class="summary">{{ news.summary }}</div>
    <div class="info">
      <span for="date">日期:</span>
      <span class="date panel" id="date">{{ news.publishDate }}</span>
      <span for="publisher">发布者:</span>
      <span class="publisher panel" id="publisher">{{ news.publisher }}</span>
      <span for="region">地区:</span>
      <span class="region panel" id="region">{{ news.region }}</span>
    </div>
  </div>
</template>
<script lang="ts" setup>
import { useCollectStore } from '@/stores/useCollectStore'
const collectstore = useCollectStore()
import { id } from 'element-plus/es/locales.mjs'
import { toRef } from 'vue'
// import { defineProps } from 'vue'
import { onBeforeMount } from 'vue'
const props = withDefaults(
  defineProps<{
    news: Record<string, any>
    showSource?: boolean // 新增 prop，默认为 false
  }>(),
  {
    showSource: false,
  },
)
// const isCollected = ref(false) // Removed local state in favor of props

onBeforeMount(() => {
  // 使用 toRef 让子组件对传入的 prop 保持响应式，而不是拷贝一份初始值
  const news = toRef(props, 'news')
  // console.log(news.value, typeof news.value.id)
  // news.value.summary =
  //   news.value.summary.length > 30 ? news.value.summary.slice(0, 30) + '...' : news.value.summary
})

const emit = defineEmits(['bookmark'])

const handlecollect = (e: number) => {
  // collectstore.toggleCollect(e)
  // isCollected.value = !isCollected.value
  emit('bookmark', e)
}

const getnews = () => {
  // 获取新闻内容（父组件处理）
}
</script>
<style scoped>
.border {
  position: relative;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  padding: 18px;
  margin: 20px 20px;
  width: 96%;
  height: auto;
  border: solid 1px #e0e0e0;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
  background-color: #f5f7fa;
  border-radius: 4px;

  /* box-sizing: border-box; */
  box-sizing: border-box;
  color: black;
  display: flex;
  flex-direction: column;
  margin-left: 10px;
}
.border:hover {
  border: 2px solid rgb(102, 177, 255);
  box-shadow: 0 2px 12px 0 rgba(64, 158, 255, 0.2);
  cursor: pointer;
}
.title {
  font-size: 23px;

  font-weight: bold;
  margin-bottom: 10px;
  color: #333;
  padding-right: 70px; /* Prevent overlap with absolute positioned source label/icon */
}
.panel {
  background-color: #f0f2f5;
  border-radius: 4px;
  padding: 2px 6px;
  margin-right: 10px;
}
.info {
  margin-top: 15px;
  font-size: 14px;
  color: #666;
}
.collection {
  position: absolute;
  right: 15px;
  top: 15px;
  cursor: pointer;
}

.collection-size {
  width: 24px;
  height: 24px;
}

.source-label {
  position: absolute;
  right: 15px;
  top: 8px; /* Moved up as requested */
  font-size: 14px;
  color: #909399; /* 浅灰色文字 */
}
</style>
