<template>
  <div class="simple-card" @click="handleClick">
    <div class="content">
      <div class="title">{{ news.title }}</div>
    </div>
    <div class="collection" @click.stop="handleBookmark">
      <img src="@/assets/书签.svg" alt="" class="collection-size" v-show="!news.is_collected" />
      <img src="@/assets/已收藏.svg" alt="" class="collection-size" v-show="news.is_collected" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { toRef } from 'vue'

const props = defineProps<{ news: Record<string, any> }>()
const emit = defineEmits(['click', 'bookmark'])

const handleClick = () => {
  emit('click')
}

const handleBookmark = () => {
  emit('bookmark', props.news.id)
}
</script>

<style scoped>
.simple-card {
  position: relative;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 20px; /* Increased padding */
  padding-right: 60px; /* More space for icon */
  margin-bottom: 15px; /* Increased spacing */
  background-color: #fff;
  cursor: pointer;
  transition: all 0.3s;
  display: flex;
  align-items: center;
  min-height: 80px; /* Taller */
  width: 100%; /* Force full width */
  box-sizing: border-box; /* Include padding in width */
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05); /* Subtle shadow by default */
}

.simple-card:hover {
  box-shadow: 0 4px 16px 0 rgba(0, 0, 0, 0.1);
  border-color: #409eff;
}

.content {
  flex: 1;
}

.title {
  font-size: 18px; /* Larger font */
  font-weight: 500;
  color: #303133;
  line-height: 1.5;
}

.collection {
  position: absolute;
  right: 15px;
  top: 50%;
  transform: translateY(-50%);
  cursor: pointer;
  display: flex;
  align-items: center;
}

.collection-size {
  width: 20px;
  height: 20px;
}
</style>
