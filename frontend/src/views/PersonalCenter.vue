<template>
  <div class="personal-center-layout">
    <el-container class="main-container">
      <el-header class="header-area">
        <HeaderBar />
      </el-header>

      <el-container class="content-container">
        <!-- Sidebar -->
        <el-aside width="240px" class="sidebar">
          <div class="menu-card" v-if="currentView === 'main'">
            <el-menu default-active="1" class="custom-menu" @select="handleSelect">
              <el-menu-item index="1">
                <el-icon><User /></el-icon>
                <span>个人信息</span>
              </el-menu-item>
              <el-menu-item index="2">
                <el-icon><DataBoard /></el-icon>
                <span>我的研究</span>
              </el-menu-item>
              <el-menu-item index="3">
                <el-icon><RefreshRight /></el-icon>
                <span>最近操作</span>
              </el-menu-item>
              <el-menu-item index="4">
                <el-icon><Menu /></el-icon>
                <span>{{ supplierMode === 'custom' ? '模型管理' : '模型供应商配置' }}</span>
              </el-menu-item>
              <el-menu-item index="5">
                <el-icon><Lock /></el-icon>
                <span>安全中心</span>
              </el-menu-item>
            </el-menu>
          </div>

          <!-- Sidebar for KB Detail View -->
          <div class="menu-card kb-detail-sidebar" v-else-if="currentView === 'kb-detail'">
            <div class="kb-sidebar-header">
              <h3>{{ selectedKb?.name || '知识库' }}</h3>
            </div>
            <div class="kb-sidebar-group-title">▼ 分类</div>
            <el-menu default-active="all" class="custom-menu">
              <el-menu-item index="all">
                <span>全部</span>
              </el-menu-item>
              <el-menu-item index="collected">
                <span>来自收藏</span>
              </el-menu-item>
              <el-menu-item index="uploaded">
                <span>来自上传</span>
              </el-menu-item>
            </el-menu>
          </div>
        </el-aside>

        <!-- Main Content -->
        <el-main class="main-content">
          <!-- Main View wrapper -->
          <div v-show="currentView === 'main'" class="main-view-wrapper">
            <!-- Personal Info -->
            <div class="content-card" v-show="activeMenu === '1'">
              <div class="card-header">
                <h2>个人信息</h2>
              </div>

              <div class="profile-header">
                <div class="avatar-section">
                  <!-- Avatar upload / display -->
                  <el-upload
                    class="avatar-uploader"
                    action=""
                    :show-file-list="false"
                    :http-request="handleAvatarUpload"
                    :disabled="!isEditing"
                  >
                    <el-avatar :size="80" :src="userInfo.avatar || defaultAvatar" />
                  </el-upload>
                  <div class="user-info-brief">
                    <h3>{{ userInfo.username || '未知用户' }}</h3>
                    <p>UID: {{ userInfo.id || '暂无' }}</p>
                  </div>
                </div>
                <el-button type="primary" class="edit-btn" @click="toggleEdit">
                  {{ isEditing ? '保存个人信息' : '编辑个人信息' }}
                </el-button>
              </div>

              <el-form :model="userInfo" label-width="80px" label-position="left" class="info-form">
                <el-row :gutter="40">
                  <el-col :span="12">
                    <el-form-item label="用户名">
                      <el-input
                        v-model="userInfo.username"
                        :disabled="!isEditing"
                        placeholder="请输入用户名"
                      />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="邮箱">
                      <el-input
                        v-model="userInfo.email"
                        :disabled="!isEditing"
                        placeholder="请输入邮箱"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>

                <el-row :gutter="40">
                  <el-col :span="12">
                    <el-form-item label="所属机构">
                      <el-input
                        v-model="userInfo.organization"
                        :disabled="!isEditing"
                        placeholder="请输入所属机构"
                      />
                    </el-form-item>
                  </el-col>
                  <el-col :span="12">
                    <el-form-item label="研究领域">
                      <el-select
                        v-model="userInfo.research_field_id"
                        :disabled="!isEditing"
                        placeholder="请选择"
                        class="w-full"
                      >
                        <el-option
                          v-for="(item, index) in researchFields"
                          :key="item?.id || item?.value || index"
                          :label="item?.name || item?.label || item"
                          :value="item?.name || item?.value || item"
                        />
                      </el-select>
                    </el-form-item>
                  </el-col>
                </el-row>

                <el-row>
                  <el-col :span="24">
                    <el-form-item label="个人简介" class="textarea-item">
                      <el-input
                        v-model="userInfo.biodata"
                        type="textarea"
                        :rows="4"
                        :disabled="!isEditing"
                        placeholder="请输入个人简介"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>

                <el-row class="logout-row">
                  <el-col :span="24" style="text-align: center; margin-top: 20px">
                    <el-button
                      type="danger"
                      plain
                      class="logout-btn"
                      @click="logout"
                      style="width: 200px; height: 40px; border-radius: 8px"
                    >
                      退出登录
                    </el-button>
                  </el-col>
                </el-row>
              </el-form>
            </div>

            <!-- My Research -->
            <div class="content-card" v-show="activeMenu === '2'" v-loading="loadingKnowledgeBases">
              <div class="card-header flex-header">
                <h2>
                  我的研究 <span class="kb-count">共{{ knowledgeBaseCount }}个知识库</span>
                </h2>
              </div>
              <div class="kb-list-container">
                <div v-if="knowledgeBases.length === 0" class="empty-state">
                  <p>暂无知识库</p>
                </div>
                <div class="kb-card" v-for="kb in knowledgeBases" :key="kb.knowledge_base_id">
                  <div class="kb-left">
                    <div class="icon-wrapper">
                      <el-icon class="folder-icon"><Folder /></el-icon>
                    </div>
                    <div class="kb-info">
                      <h3>{{ kb.name }}</h3>
                      <div class="kb-stats">
                        <span>数量: {{ kb.item_count }}</span>
                        <span class="divider"></span>
                        <span>最近更新: {{ formatDate(kb.updated_at) }}</span>
                      </div>
                    </div>
                  </div>
                  <div class="kb-actions">
                    <el-button
                      link
                      type="primary"
                      class="action-link"
                      @click="viewKnowledgeBase(kb)"
                      >查看</el-button
                    >
                    <el-button
                      link
                      type="primary"
                      class="action-link"
                      @click="viewAnalysisRecords(kb)"
                      >数据分析记录</el-button
                    >
                    <el-button
                      link
                      type="primary"
                      class="action-link"
                      @click="viewAnalysisReports(kb)"
                      >分析报告记录</el-button
                    >
                  </div>
                </div>
              </div>
            </div>

            <!-- Model Management -->
            <div class="content-card model-management-card" v-show="activeMenu === '4'">
              <div class="card-header">
                <h2>{{ supplierMode === 'custom' ? '模型管理' : '模型供应商配置' }}</h2>
              </div>
              <div class="model-content">
                <!-- Left: Model Configuration -->
                <div class="model-config-section">
                  <h3>模型配置</h3>
                  <el-form
                    :model="modelConfigForm"
                    label-width="90px"
                    label-position="left"
                    class="model-form"
                  >
                    <el-form-item label="供应商">
                      <!-- Mode: Custom -->
                      <el-select
                        v-if="supplierMode === 'custom'"
                        v-model="supplierMode"
                        class="w-full"
                      >
                        <el-option label="自定义" value="custom" />
                        <el-option label="选择已有供应商" value="existing" />
                      </el-select>

                      <!-- Mode: Existing -->
                      <el-select
                        v-else
                        v-model="dummyExistingValue"
                        placeholder="选择已有供应商"
                        class="w-full custom-supplier-select"
                        popper-class="supplier-popper"
                        :fit-input-width="true"
                      >
                        <!-- 搜索栏 -->
                        <div class="supplier-search-box">
                          <el-input
                            v-model="searchQuery"
                            placeholder="搜索模型平台"
                            :prefix-icon="Search"
                          />
                        </div>

                        <!-- 切换回自定义 -->
                        <el-option
                          label="切换回自定义配置"
                          value="custom"
                          @click="supplierMode = 'custom'"
                          class="switch-back-option"
                        >
                          <span style="color: #3182ce; font-weight: 500">👈 切换回自定义配置</span>
                        </el-option>

                        <!-- 供应商列表 -->
                        <el-option
                          v-for="platform in filteredPlatforms"
                          :key="platform.id"
                          :label="platform.name"
                          :value="platform.id"
                          class="supplier-option"
                        >
                          <div class="platform-item" @click.stop="togglePlatformStatus(platform)">
                            <div class="platform-left">
                              <el-avatar
                                v-if="platform.icon"
                                :size="24"
                                :src="platform.icon"
                                class="platform-icon"
                              />
                              <div v-else class="platform-icon-empty"></div>
                              <span class="platform-name">{{ platform.name }}</span>
                            </div>
                            <div v-if="platform.status === 'on'" class="status-badge on">ON</div>
                          </div>
                        </el-option>
                      </el-select>
                    </el-form-item>

                    <div v-show="supplierMode === 'custom'">
                      <el-form-item label="API 密钥">
                        <el-input v-model="modelConfigForm.apiKey" placeholder="请输入API Key" />
                      </el-form-item>
                      <el-form-item label="BASE URL">
                        <el-input v-model="modelConfigForm.baseUrl" placeholder="请输入" />
                      </el-form-item>
                      <el-form-item label="模型名称">
                        <el-input v-model="modelConfigForm.modelName" placeholder="请输入" />
                      </el-form-item>
                      <div class="submit-btn-wrapper">
                        <el-button type="primary" class="gradient-btn" @click="handleConfigSubmit"
                          >完成配置</el-button
                        >
                      </div>
                    </div>
                  </el-form>
                </div>

                <!-- Right: Added Models -->
                <div class="model-list-section">
                  <h3>管理已添加模型</h3>
                  <div class="added-models-box">
                    <div
                      class="added-model-item"
                      v-for="(model, index) in addedModels"
                      :key="index"
                    >
                      <div class="model-info">
                        <el-avatar :size="32" :src="model.icon" class="model-icon">
                          {{ model.name.charAt(0) }}
                        </el-avatar>
                        <span class="model-name">{{ model.name }}</span>
                      </div>
                      <div class="model-actions">
                        <el-button link type="primary" class="edit-link">编辑</el-button>
                        <el-button link type="danger" class="delete-link">删除</el-button>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <!-- End Main View wrapper -->

          <!-- KB Detail View Content -->
          <div class="content-card kb-articles-card" v-if="currentView === 'kb-detail'">
            <div class="card-header kb-detail-header">
              <el-button link @click="currentView = 'main'" class="back-btn">
                <el-icon><ArrowLeft /></el-icon>返回
              </el-button>
              <h2>{{ selectedKb?.name }}中的全部文章</h2>
            </div>
            <div class="article-list-container" v-loading="loadingArticles">
              <div v-if="kbArticles.length === 0" class="empty-state">
                <p>暂无数据</p>
              </div>
              <div class="article-item" v-for="item in kbArticles" :key="item.id || item.news_id">
                <div class="article-content">
                  <h3>{{ item.title || item.news?.title || '未命名文章' }}</h3>
                  <p class="article-snippet">
                    {{
                      item.summary ||
                      item.news?.summary ||
                      item.content?.substring(0, 80) ||
                      item.news?.content?.substring(0, 80) ||
                      '暂无内容简介...'
                    }}
                  </p>
                  <div class="article-meta">
                    <span
                      >日期: {{ formatDate(item.date || item.created_at || item.news?.date) }}</span
                    >
                    <span class="meta-divider"></span>
                    <span
                      >发布者:
                      {{ item.author || item.publisher || item.news?.publisher || '未知' }}</span
                    >
                    <span class="meta-divider"></span>
                    <span>地区: {{ item.region || item.news?.region || '未知' }}</span>
                  </div>
                </div>
                <div class="article-action">
                  <div class="bookmark-icon-wrap">
                    <el-icon><CollectionTag /></el-icon>
                  </div>
                </div>
              </div>
            </div>

            <div class="pagination-wrapper" v-if="totalArticles > 0">
              <el-pagination
                v-model:current-page="currentPage"
                :page-size="pageSize"
                :total="totalArticles"
                layout="prev, pager, next"
                class="custom-pagination"
                @current-change="handlePageChange"
              />
            </div>
          </div>
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  User,
  DataBoard,
  RefreshRight,
  Lock,
  Folder,
  Menu,
  Search,
  ArrowLeft,
  CollectionTag,
} from '@element-plus/icons-vue'
import HeaderBar from '@/components/HeaderBar.vue'
import { getuserinfo, updateuserinfo, getresearchfield, uploadavatar } from '@/api/users'
import { getKnowledgeBase, getKnowledgeBaseNews } from '@/api/collection'
import { useUserStore } from '@/stores/users'

const userStore = useUserStore()
const router = useRouter()
const activeMenu = ref('1')
const isEditing = ref(false)
const currentView = ref('main')
const researchFields = ref<any[]>([])

const logout = () => {
  localStorage.removeItem('token')
  localStorage.removeItem('loginstate')
  userStore.clearUserInfo()
  window.location.href = '/login'
}

const userInfo = ref({
  id: '',
  username: '',
  email: '',
  organization: '',
  research_field_id: '',
  biodata: '',
  avatar: '',
})

const defaultAvatar = 'https://cube.elemecdn.com/3/7c/3ea6beec64369c2642b92c6726f1epng.png'

const fetchResearchFields = async () => {
  try {
    const res: any = await getresearchfield()
    if (res.code === 200 || res.data) {
      researchFields.value = res.data?.data || res.data || []
    }
  } catch (err) {
    console.error('Failed to fetch research fields', err)
  }
}

const fetchUserInfo = async () => {
  try {
    const res: any = await getuserinfo()
    const data = res?.data?.data || res?.data || {}
    userInfo.value = {
      id: data.id || userStore.userInfo.id || '',
      username: data.nickname || data.username || userStore.userInfo.username || '',
      email: data.email || '',
      organization: data.institution || data.organization || '',
      research_field_id: data.research_field || '',
      biodata: data.bio || data.biodata || '',
      avatar: data.avatar || '',
    }
  } catch (err) {
    console.error('Failed to fetch user info', err)
    // fallback data
    userInfo.value.username = userStore.userInfo.username
    userInfo.value.id = userStore.userInfo.id
  }
}

const toggleEdit = async () => {
  if (isEditing.value) {
    // Save info
    try {
      const payload: any = {
        nickname: userInfo.value.username,
        email: userInfo.value.email,
        institution: userInfo.value.organization,
        bio: userInfo.value.biodata,
        research_field: userInfo.value.research_field_id || '',
      }

      await updateuserinfo(payload)
      ElMessage.success('个人信息更新成功')
      isEditing.value = false
      await fetchUserInfo() // refresh
    } catch (err) {
      ElMessage.error('更新失败')
    }
  } else {
    isEditing.value = true
  }
}

const handleAvatarUpload = async (options: any) => {
  if (!isEditing.value) return
  try {
    const formData = new FormData()
    formData.append('file', options.file)
    const res: any = await uploadavatar(formData)
    if (res.code === 200 || res.data) {
      ElMessage.success('头像上传成功')
      userInfo.value.avatar = res.data?.url || res.data
      await fetchUserInfo()
    }
  } catch (err) {
    ElMessage.error('上传失败')
  }
}

const knowledgeBases = ref<any[]>([])
const knowledgeBaseCount = ref(0)
const loadingKnowledgeBases = ref(false)

const selectedKb = ref<any>(null)
const kbArticles = ref<any[]>([])
const loadingArticles = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const totalArticles = ref(0)

const fetchKnowledgeBases = async () => {
  loadingKnowledgeBases.value = true
  try {
    const res: any = await getKnowledgeBase()
    if (res.code === 200) {
      knowledgeBases.value = res.data || []
      knowledgeBaseCount.value = res.total || 0
    }
  } catch (err) {
    console.error('Failed to fetch knowledge bases', err)
    ElMessage.error('获取知识库失败')
  } finally {
    loadingKnowledgeBases.value = false
  }
}

const viewKnowledgeBase = (kb: any) => {
  selectedKb.value = kb
  currentView.value = 'kb-detail'
  currentPage.value = 1
  fetchKbArticles()
}

const viewAnalysisReports = (kb: any) => {
  router.push({ path: '/datareport/history', query: { from: 'personal' } })
}

const viewAnalysisRecords = (kb: any) => {
  router.push(`/analysis-records/${kb.knowledge_base_id}`)
}

const fetchKbArticles = async () => {
  if (!selectedKb.value) return
  loadingArticles.value = true
  try {
    const res: any = await getKnowledgeBaseNews(
      selectedKb.value.knowledge_base_id,
      currentPage.value,
      pageSize.value,
    )
    if (res.code === 200) {
      const respData = res.data || {}
      kbArticles.value = respData.data || respData.records || res.data || []
      totalArticles.value = respData.total || res.total || 0
    }
  } catch (err) {
    console.error('Failed to fetch KB articles', err)
    ElMessage.error('获取文章列表失败')
  } finally {
    loadingArticles.value = false
  }
}

const handlePageChange = (val: number) => {
  currentPage.value = val
  fetchKbArticles()
}

const formatDate = (dateStr: string) => {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  return `${date.getFullYear()}.${date.getMonth() + 1}.${date.getDate()}`
}

const supplierMode = ref('custom')
const dummyExistingValue = ref('')

const modelConfigForm = ref({
  apiKey: '',
  baseUrl: '',
  modelName: '',
})

const searchQuery = ref('')

const platforms = ref([
  { id: 'custom', name: '自定义', icon: '', status: '' },
  {
    id: 'deepseek',
    name: 'DeepSeek',
    icon: 'https://cdn.oaistatic.com/_next/static/media/apple-touch-icon.82afcb2b.png',
    status: 'on',
  },
  {
    id: 'cherryin',
    name: 'CherryIN',
    icon: 'https://cdn.oaistatic.com/_next/static/media/apple-touch-icon.82afcb2b.png',
    status: '',
  },
  {
    id: 'doubao',
    name: '豆包',
    icon: 'https://cdn.oaistatic.com/_next/static/media/apple-touch-icon.82afcb2b.png',
    status: '',
  },
  {
    id: 'minimax',
    name: 'MiniMax',
    icon: 'https://cdn.oaistatic.com/_next/static/media/apple-touch-icon.82afcb2b.png',
    status: '',
  },
  {
    id: 'silicon',
    name: '硅基流动',
    icon: 'https://cdn.oaistatic.com/_next/static/media/apple-touch-icon.82afcb2b.png',
    status: '',
  },
  { id: 'model1', name: '模型1', icon: '', status: '' },
  { id: 'model2', name: '模型2', icon: '', status: '' },
  { id: 'model3', name: '模型3', icon: '', status: '' },
  { id: 'model4', name: '模型4', icon: '', status: '' },
])

const filteredPlatforms = computed(() => {
  if (!searchQuery.value) return platforms.value
  return platforms.value.filter((p) =>
    p.name.toLowerCase().includes(searchQuery.value.toLowerCase()),
  )
})

const togglePlatformStatus = (platform: any) => {
  platform.status = platform.status === 'on' ? '' : 'on'
  // In a real app, this would also add/remove from addedModels or call API
}

const addedModels = ref([
  {
    name: 'DeepSeek',
    icon: 'https://cdn.oaistatic.com/_next/static/media/apple-touch-icon.82afcb2b.png',
  },
  { name: '豆包', icon: '' },
  { name: 'MiniMax', icon: '' },
  { name: '硅基流动', icon: '' },
])

const handleConfigSubmit = () => {
  console.log('配置提交:', modelConfigForm.value)
  ElMessage.success('配置完成')
}

const handleSelect = (index: string) => {
  activeMenu.value = index
  if (index === '2') {
    fetchKnowledgeBases()
  }
}

onMounted(() => {
  fetchUserInfo()
  fetchResearchFields()
})
</script>

<style scoped lang="scss">
.personal-center-layout {
  width: 100vw;
  min-height: 100vh;
  /* background: linear-gradient(135deg, #f0f7ff 0%, #e6f0fa 100%); */
  background: radial-gradient(circle at top center, #e6f0fa 0%, #f0f7ff 100%);
  background-size: cover;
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
  max-width: 1400px;
  width: 90%;
  margin: 40px auto;
  padding: 0;
  gap: 30px;
  min-height: calc(100vh - 120px);
  align-items: flex-start;
  display: flex;
}

.sidebar {
  background: transparent;
  flex-shrink: 0;
}

.menu-card {
  background: rgba(255, 255, 255, 0.5);
  backdrop-filter: blur(20px);
  border-radius: 16px;
  padding: 16px 0;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.05);
  border: 1px solid rgba(255, 255, 255, 0.8);
  min-height: 400px;
}

.custom-menu {
  border-right: none;
  background: transparent;

  .el-menu-item {
    margin: 8px 16px;
    border-radius: 8px;
    height: 50px;
    line-height: 50px;
    color: #4a5568;
    transition: all 0.3s ease;

    &:hover {
      background: rgba(255, 255, 255, 0.9);
      color: #3182ce;
    }

    &.is-active {
      background: rgba(255, 255, 255, 0.9);
      color: #3182ce;
      font-weight: 600;
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.02);
    }

    .el-icon {
      font-size: 18px;
      margin-right: 12px;
    }
  }
}

.main-content {
  padding: 0;
  overflow: visible;
  flex-grow: 1;
}

.main-view-wrapper {
  width: 100%;
}

.content-card {
  background: rgba(255, 255, 255, 0.6);
  backdrop-filter: blur(20px);
  border-radius: 16px;
  padding: 40px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.8);
  min-height: 100%;
  width: 100%;
  box-sizing: border-box;
}

.card-header {
  h2 {
    margin: 0;
    font-size: 20px;
    color: #2d3748;
    font-weight: 600;
  }
  padding-bottom: 16px;
  border-bottom: 2px solid rgba(0, 0, 0, 0.06);
  margin-bottom: 30px;
}

.profile-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 40px;

  .avatar-section {
    display: flex;
    align-items: center;
    gap: 20px;

    .avatar-uploader {
      cursor: pointer;
      border-radius: 50%;
      border: 3px solid #fff;
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
      transition: transform 0.2s;

      &:not(.is-disabled):hover {
        transform: scale(1.05);
      }
    }

    .user-info-brief {
      h3 {
        margin: 0 0 8px 0;
        font-size: 24px;
        color: #2d3748;
        font-weight: 600;
      }
      p {
        margin: 0;
        font-size: 13px;
        color: #a0aec0;
      }
    }
  }

  .edit-btn {
    border-radius: 8px;
    padding: 10px 24px;
    background-color: #3182ce;
    border: none;
    font-weight: 500;
    transition: all 0.3s;

    &:hover {
      background-color: #2b6cb0;
      transform: translateY(-1px);
      box-shadow: 0 4px 12px rgba(49, 130, 206, 0.3);
    }
  }
}

.info-form {
  max-width: 100%;

  /* Form input overrides for the UI design */
  :deep(.el-input__wrapper),
  :deep(.el-textarea__inner) {
    border-radius: 8px;
    box-shadow: 0 0 0 1px #e2e8f0 inset;
    background-color: rgba(255, 255, 255, 0.8);
    transition: all 0.2s;

    &:hover,
    &.is-focus {
      box-shadow: 0 0 0 1px #3182ce inset;
    }
  }

  :deep(.is-disabled .el-input__wrapper),
  :deep(.is-disabled .el-textarea__inner) {
    background-color: transparent !important;
    box-shadow: 0 0 0 1px #e2e8f0 inset !important;
    color: #4a5568 !important;
    -webkit-text-fill-color: #4a5568 !important;
    cursor: default;
  }

  :deep(.el-form-item__label) {
    font-weight: 500;
    color: #4a5568;
  }

  .w-full {
    width: 100%;
  }

  .textarea-item {
    :deep(.el-form-item__label) {
      padding-top: 8px;
    }
  }

  .el-form-item {
    margin-bottom: 28px;
  }
}

.flex-header {
  display: flex;
  align-items: baseline;

  .kb-count {
    font-size: 14px;
    color: #a0aec0;
    margin-left: 16px;
    font-weight: 400;
  }
}

.kb-list-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
  max-width: 900px;
  margin: 0 auto;
}

.kb-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 24px;
  background: white;
  border-radius: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.03);
  border: 1px solid rgba(0, 0, 0, 0.05);
  transition: all 0.3s ease;

  &:hover {
    box-shadow: 0 8px 20px rgba(49, 130, 206, 0.08);
    transform: translateY(-2px);
  }

  .kb-left {
    display: flex;
    align-items: center;
    gap: 20px;

    .icon-wrapper {
      width: 48px;
      height: 48px;
      border-radius: 10px;
      background: #f0f7ff;
      display: flex;
      align-items: center;
      justify-content: center;

      .folder-icon {
        font-size: 24px;
        color: #3182ce;
      }
    }
  }

  .kb-info {
    h3 {
      margin: 0 0 8px 0;
      font-size: 16px;
      color: #2d3748;
      font-weight: 600;
    }

    .kb-stats {
      font-size: 13px;
      color: #a0aec0;
      display: flex;
      align-items: center;

      .divider {
        width: 1px;
        height: 12px;
        background: #e2e8f0;
        margin: 0 12px;
      }
    }
  }

  .kb-actions {
    display: flex;
    gap: 12px;

    .action-link {
      font-size: 13px;
      font-weight: 500;
      color: #3182ce;

      &:hover {
        color: #2b6cb0;
      }
    }
  }
}

.empty-state {
  text-align: center;
  padding: 60px 0;
  color: #a0aec0;
  font-size: 15px;
}

/* Model Management specific styles */
.model-content {
  display: flex;
  gap: 60px;
  margin-top: 20px;

  @media (max-width: 992px) {
    flex-direction: column;
  }
}

.model-config-section,
.model-list-section {
  flex: 1;

  h3 {
    font-size: 16px;
    color: #4a5568;
    margin: 0 0 24px 0;
    font-weight: 600;
  }
}

.model-form {
  :deep(.el-form-item) {
    margin-bottom: 24px;
    align-items: center;
  }

  :deep(.el-form-item__label) {
    font-weight: 500;
    color: #4a5568;
    padding-right: 20px;
  }

  :deep(.el-input__wrapper) {
    border-radius: 8px;
    box-shadow: 0 0 0 1px #e2e8f0 inset;
    background-color: transparent;

    &:hover,
    &.is-focus {
      box-shadow: 0 0 0 1px #3182ce inset;
    }
  }

  .submit-btn-wrapper {
    display: flex;
    justify-content: center;
    margin-top: 40px;

    .gradient-btn {
      width: 140px;
      height: 40px;
      border-radius: 20px;
      background: linear-gradient(90deg, #3182ce, #63b3ed);
      border: none;
      font-weight: 500;
      box-shadow: 0 4px 14px rgba(49, 130, 206, 0.4);
      transition:
        transform 0.2s,
        box-shadow 0.2s;

      &:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(49, 130, 206, 0.5);
      }
    }
  }
}

.added-models-box {
  background: white;
  border-radius: 16px;
  border: 1px solid #e2e8f0;
  padding: 16px 24px;
  min-height: 350px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.02);
}

.added-model-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 0;
  border-bottom: 1px solid #f7fafc;

  &:last-child {
    border-bottom: none;
  }

  .model-info {
    display: flex;
    align-items: center;
    gap: 16px;

    .model-icon {
      background: #ebf8ff;
      color: #3182ce;
      font-weight: 600;
    }

    .model-name {
      color: #4a5568;
      font-size: 15px;
      font-weight: 500;
    }
  }

  .model-actions {
    display: flex;
    gap: 12px;

    .edit-link {
      font-size: 13px;
    }

    .delete-link {
      font-size: 13px;
      color: #e53e3e;

      &:hover {
        color: #c53030;
      }
    }
  }
}

/* Custom dropdown styles */
.supplier-popper {
  border-radius: 12px !important;
  overflow: hidden;
  padding: 0 !important;

  .supplier-search-box {
    padding: 12px;
    background: #fff;
    border-bottom: 1px solid #f0f2f5;

    :deep(.el-input__wrapper) {
      border-radius: 8px;
      background-color: #f7fafc;
      box-shadow: none;

      &:hover,
      &.is-focus {
        box-shadow: 0 0 0 1px #cbd5e0 inset;
      }
    }
  }
}

.supplier-option {
  padding: 8px 16px !important;
  height: auto !important;
  line-height: normal !important;

  .platform-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    width: 100%;
    padding: 6px 0;

    .platform-left {
      display: flex;
      align-items: center;
      gap: 12px;

      .platform-icon {
        background-color: transparent;
      }

      .platform-icon-empty {
        width: 24px;
        height: 24px;
        border-radius: 50%;
        border: 1px solid #cbd5e0;
      }

      .platform-name {
        color: #4a5568;
        font-weight: 500;
        font-size: 14px;
      }
    }

    .status-badge {
      font-size: 12px;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 10px;

      &.on {
        background-color: #c6f6d5;
        color: #38a169;
      }
    }
  }

  &.hover {
    background-color: #f7fafc !important;
  }
}

.switch-back-option {
  border-bottom: 1px solid #f0f2f5;
  background-color: #f8fafc;

  &:hover {
    background-color: #edf2f7 !important;
  }
}

/* KB Detail View Styles */
.kb-detail-sidebar {
  padding: 16px 0 !important;

  .kb-sidebar-header {
    padding: 0 20px 16px;

    h3 {
      font-size: 16px;
      color: #2d3748;
      font-weight: 600;
      margin: 0;
    }
  }

  .kb-sidebar-group-title {
    font-size: 13px;
    color: #4a5568;
    padding: 12px 20px 8px;
    font-weight: 500;
  }

  .el-menu-item {
    padding-left: 32px !important;
    height: 44px;
    line-height: 44px;

    &.is-active {
      background-color: #ebf4ff !important;
      color: #3182ce;
      font-weight: 600;
      border-radius: 8px;
      margin: 4px 12px;
    }
  }
}

.kb-articles-card {
  padding: 30px 40px;
  height: 100%;
  max-height: calc(100vh - 120px);
  display: flex;
  flex-direction: column;
  box-sizing: border-box;

  .kb-detail-header {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    border-bottom: 2px solid rgba(0, 0, 0, 0.08);
    padding-bottom: 16px;
    margin-bottom: 24px;

    h2 {
      border: none;
      padding: 0;
      margin: 0;
    }

    .back-btn {
      font-size: 14px;
      margin-right: 16px;
      color: #4a5568;

      &:hover {
        color: #3182ce;
      }

      .el-icon {
        margin-right: 4px;
      }
    }
  }
}

.article-list-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
  flex: 1;
  overflow-y: auto;
  padding-right: 8px; /* reserved space for scrollbar */

  /* Custom Scrollbar Styles */
  &::-webkit-scrollbar {
    width: 6px;
  }
  &::-webkit-scrollbar-thumb {
    background-color: #cbd5e0;
    border-radius: 4px;
  }
  &::-webkit-scrollbar-track {
    background-color: transparent;
  }

  .article-item {
    display: flex;
    justify-content: space-between;
    background: white;
    border: 1px solid #edf2f7;
    border-radius: 12px;
    padding: 24px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.02);
    transition: box-shadow 0.2s;

    &:hover {
      box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
    }

    .article-content {
      flex: 1;

      h3 {
        margin: 0 0 12px 0;
        font-size: 18px;
        color: #2d3748;
        font-weight: 600;
      }

      .article-snippet {
        margin: 0 0 16px 0;
        font-size: 14px;
        color: #4a5568;
        line-height: 1.6;
        display: -webkit-box;
        -webkit-line-clamp: 2;
        line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }

      .article-meta {
        display: flex;
        align-items: center;
        font-size: 13px;
        color: #a0aec0;

        .meta-divider {
          margin: 0 12px;
          height: 10px;
          width: 1px;
          background: #e2e8f0;
        }
      }
    }

    .article-action {
      display: flex;
      align-items: flex-start;
      margin-left: 20px;

      .bookmark-icon-wrap {
        background: #ebf8ff;
        width: 36px;
        height: 36px;
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
        color: #3182ce;
        font-size: 20px;
        cursor: pointer;

        &:hover {
          background: #3182ce;
          color: white;
        }
      }
    }
  }
}

.pagination-wrapper {
  flex-shrink: 0;
  margin-top: 24px;
  display: flex;
  justify-content: center;

  .custom-pagination {
    --el-pagination-bg-color: transparent;
    --el-pagination-hover-color: #3182ce;
  }
}
</style>
