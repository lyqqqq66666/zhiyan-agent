<template>
  <div class="common-layout">
    <el-container class="el-container">
      <el-header class="el-header">
        <HeaderBar />
      </el-header>
      <el-main class="el-main">
        <div class="text-center">
          <h1 class="text-4xl">面向文科研究的学术能力训练平台</h1>
          <p class="text-lg">聚焦文献研读、研究设计、数据分析与学术表达，提供系统化智能训练支持</p>
        </div>
        <div class="input">
          <div class="search-btn">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24">
              <path
                fill="none"
                stroke="currentColor"
                stroke-linecap="round"
                stroke-linejoin="round"
                stroke-width="2"
                data-swindex="0"
                d="M3 10a7 7 0 1 0 14 0a7 7 0 1 0-14 0m18 11l-6-6"
              ></path>
            </svg>
          </div>
          <input
            v-model="input"
            type="text"
            class="search-input"
            placeholder="请输入你要检索的关键词"
            @input="handleSearch"
            @focus="showDropdown = true"
          />
          <div v-if="showDropdown && searchResults.length > 0" class="search-dropdown">
            <div
              v-for="item in searchResults"
              :key="item.id"
              class="dropdown-item"
              @click="selectItem(item)"
            >
              {{ item.title }}
            </div>
          </div>
        </div>
        <HomeAgentEntry />
      </el-main>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import router from '@/router'
import emitter from '@/utils/emitter'
import HeaderBar from '@/components/HeaderBar.vue'
import HomeAgentEntry from '@/components/Agent/HomeAgentEntry.vue'
import { getSearchSuggest } from '@/api/SecondApi/search'

const activeIndex = ref('1')
const input = ref('')
const searchResults = ref<Array<{title: string, id: number}>>([])
const showDropdown = ref(false)
let debounceTimer: number | null = null

const handleSearch = (event: Event) => {
  const target = event.target as HTMLInputElement
  const value = target.value

  if (debounceTimer) {
    clearTimeout(debounceTimer)
  }

  if (value.trim()) {
    debounceTimer = window.setTimeout(async () => {
      try {
        const response = await getSearchSuggest(value, 10)
        if (response.data) {
          searchResults.value = response.data
          showDropdown.value = true
        }
      } catch (error) {
        console.error('搜索失败:', error)
        searchResults.value = []
      }
    }, 300)
  } else {
    searchResults.value = []
    showDropdown.value = false
  }
}

const selectItem = (item: {title: string, id: number}) => {
  showDropdown.value = false
  // 跳转到数据收集页面，传递搜索参数
  router.push({
    path: '/data-collect',
    query: {
      keyword: input.value,
      dateRange: '近一年',
      page: '1',
      pageSize: '100',
      articleId: String(item.id),
    }
  })
}
</script>

<style scoped>
.common-layout {
  width: 100vw;
  height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: #f5f5f5; /* 测试可见效果 */
}
.el-header {
  background-color: #f5f5f5; /* 测试可见效果 */
  color: #374151;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  /* flex-shrink: 0; 防止头部被压缩 */
  z-index: 100; /* 确保头部在最上层 */
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1); /* 添加阴影效果 */
}
.el-container {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.el-main {
  background-color: #f5f5f5; /* 测试可见效果 */
  display: flex;
  align-items: center;
  flex-direction: column;
  background-image: url('@/assets/main.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  box-sizing: border-box;
}
.text-4xl {
  font-size: 2.25rem; /* Tailwind CSS text-4xl */
  line-height: 2.5rem; /* Tailwind CSS leading-10 */
  font-weight: 800; /* Tailwind CSS font-bold */
  color: rgb(17 24 39 / var(--tw-text-opacity, 1));
}
.text-center {
  padding: 1rem 3rem;
  display: flex;
  justify-content: center;
  align-items: center;
  flex-direction: column;
  margin-top: 80px;
}
.text-lg {
  line-height: 1.75rem; /* Tailwind CSS leading-7 */
  margin-top: 0.5rem; /* Tailwind CSS mt-2 */
  color: rgb(55 65 81 / var(--tw-text-opacity, 1));
}
.card-container {
  width: 100%;
  max-width: 1200px;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 1.5rem;
  margin-top: 3.5rem;
}

.el-card {
  border-radius: 0.5rem; /* Tailwind CSS rounded-lg */
}

.card-title {
  font-size: 1.25rem; /* Tailwind CSS text-xl */
  font-weight: 700; /* Tailwind CSS font-bold */
  margin-bottom: 0.75rem; /* Tailwind CSS mb-3 */
  color: rgb(17 24 39 / var(--tw-text-opacity, 1));
}
.input {
  margin-top: 40px;
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 550px;
  height: 50px;
  /* background: transparent; */
  /* opacity: 0.5; */
  border-radius: 20px;
  box-shadow: 0px 4px 4px rgba(0, 0, 0, 0.25);
  border: 1px solid #d1d5db;
}
.search-btn {
  margin-left: 20px;
  color: #9ca3af;
  display: flex;
  align-items: center;
  justify-content: center;
}
.search-btn:hover {
  cursor: pointer;
  color: #1e1f20;
}
.search-input {
  width: 88%;
  height: 70%;
  border: none;
  outline: none;
  border-radius: 20px;
  background-color: #fff;
  padding: 0 20px;
  font-size: 16px;
}
.search-input::placeholder {
  color: #9ca3af;
}
.search-dropdown {
  position: absolute;
  top: 60px;
  left: 0;
  right: 0;
  background-color: #ffffff;
  border-radius: 10px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  max-height: 350px;
  overflow-y: auto;
  z-index: 1000;
  scrollbar-width: none;
}
.dropdown-item {
  padding: 12px 16px;
  cursor: pointer;
  border-bottom: 1px solid #999;
  transition: background-color 0.2s;
  font-size: 18px;
}
.dropdown-item:last-child {
  border-bottom: none;
}
.dropdown-item:hover {
  background-color: #f5f5f5;
}
</style>
