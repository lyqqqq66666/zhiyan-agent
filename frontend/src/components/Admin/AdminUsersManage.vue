<template>
  <div class="user-management-container">
    <div class="filter-card">
      <el-form :inline="true" :model="form" class="filter-form">
        <el-form-item label="用户名">
          <el-input v-model="form.username" placeholder="请输入" clearable />
        </el-form-item>
        <el-form-item label="手机号">
          <el-input v-model="form.phone" placeholder="请输入" clearable />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="form.email" placeholder="请输入" clearable />
        </el-form-item>
        <el-form-item label="所属机构">
          <el-input v-model="form.institution" placeholder="请输入" clearable />
        </el-form-item>
        <el-form-item label="账号状态">
          <el-select v-model="form.status" placeholder="请选择" clearable style="width: 100px">
            <el-option label="正常" value="正常" />
            <el-option label="已停用" value="已停用" />
          </el-select>
        </el-form-item>

        <el-form-item>
          <el-button type="primary" @click="handleFilter">筛选</el-button>
        </el-form-item>
      </el-form>
    </div>

    <div class="table-card">
      <el-table
        :data="tableData"
        style="width: 100%"
        stripe
        v-loading="loading"
        :header-cell-style="{ background: '#a0cfff', color: '#303133', fontWeight: 'bold' }"
      >
        <el-table-column prop="username" label="用户名" min-width="100" />
        <el-table-column prop="phone" label="手机号" min-width="120" />
        <el-table-column prop="email" label="邮箱" min-width="180" />
        <el-table-column prop="institution" label="所属机构" min-width="160" />

        <el-table-column prop="loginFreq" label="登录频次" sortable min-width="100" />

        <el-table-column label="账号状态" min-width="100">
          <template #default="scope">
            <el-tag
              :type="scope.row.status === '正常' ? 'success' : 'warning'"
              effect="light"
              round
              class="custom-tag"
            >
              {{ scope.row.status }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column label="查看" min-width="100">
          <template #default>
            <el-link type="primary" :underline="false">操作记录</el-link>
          </template>
        </el-table-column>

        <el-table-column label="操作" min-width="150">
          <template #default="scope">
            <el-link type="primary" :underline="false" style="margin-right: 16px;">查看信息</el-link>
            <el-link
              :type="scope.row.status === '正常' ? 'danger' : 'warning'"
              :underline="false"
              @click="toggleStatus(scope.row)"
            >
              {{ scope.row.status === '正常' ? '停用' : '恢复' }}
            </el-link>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :background="true"
          layout="total, sizes, prev, pager, next, jumper"
          :total="totalData"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getUserList } from '@/api/SecondApi/admin'

// 筛选表单数据
const form = reactive({
  username: '',
  phone: '',
  email: '',
  institution: '',
  status: '正常'
})

// 分页器相关数据
const currentPage = ref(1)
const pageSize = ref(10)
const totalData = ref(100) // 假设总共有100条数据

// 表格数据
const tableData = ref([])

// 加载状态
const loading = ref(false)

// 获取用户列表数据
const fetchTableData = async () => {
  try {
    loading.value = true
    
    // 计算跳过的记录数
    const skip = (currentPage.value - 1) * pageSize.value
    
    // 处理状态参数
    let is_active = 0
    if (form.status === '正常') {
      is_active = 1
    } else if (form.status === '已停用') {
      is_active = 0
    }
    
    // 调用接口获取数据
    const res = await getUserList(
      skip,
      pageSize.value,
      form.username || '',
      form.phone || '',
      form.email || '',
      form.institution || '',
      is_active
    )
    
    if (res.code === 200) {
      // 处理返回的数据，映射到表格需要的格式
      tableData.value = res.data.map(item => ({
        id: item.id,
        username: item.nickname || '',
        phone: item.phone || '',
        email: item.email || '',
        institution: item.institution || '',
        loginFreq: item.login_count || 0,
        status: item.is_active ? '正常' : '已停用'
      }))
      
      // 更新总数据量
      totalData.value = res.total || 0
    } else {
      ElMessage.error(res.message || '获取用户列表失败')
    }
  } catch (error) {
    console.error('获取用户列表出错:', error)
    ElMessage.error('获取用户列表出错，请稍后重试')
  } finally {
    loading.value = false
  }
}

// 筛选操作
const handleFilter = () => {
  ElMessage.success('筛选已触发，准备请求第一页数据')
  currentPage.value = 1 // 筛选时通常重置回第一页
  fetchTableData() // 调用接口获取数据
}

// 分页操作：切换每页条数
const handleSizeChange = (val) => {
  console.log(`每页 ${val} 条`)
  pageSize.value = val
  currentPage.value = 1
  fetchTableData()
}

// 分页操作：切换页码
const handleCurrentChange = (val) => {
  console.log(`当前页: ${val}`)
  currentPage.value = val
  fetchTableData()
}

// 停用/恢复 操作
const toggleStatus = (row) => {
  if (row.status === '正常') {
    row.status = '已停用'
    ElMessage.warning(`已停用 ${row.username}`)
  } else {
    row.status = '正常'
    ElMessage.success(`已恢复 ${row.username}`)
  }
}

// 组件挂载时获取数据
onMounted(() => {
  fetchTableData()
})
</script>

<style scoped>
.user-management-container {
  display: flex;
  flex-direction: column;
  gap: 20px;
  height: 100%;
}

/* 顶部筛选卡片 */
.filter-card {
  background-color: #ffffff;
  padding: 16px 20px 0 20px;
  border-radius: 8px;
  border: 1px solid #ebeef5;
}

.filter-form .el-form-item {
  margin-bottom: 16px;
  margin-right: 10px;
}
.filter-form .el-form-item .el-input {
  width: 170px;
}

/* 底部表格卡片 */
.table-card {
  background-color: #ffffff;
  padding: 20px;
  border-radius: 8px;
  border: 1px solid #ebeef5;
  flex: 1;
  display: flex;
  flex-direction: column;
}

/* 斑马纹颜色微调，匹配设计图较深的灰色 */
:deep(.el-table--striped .el-table__body tr.el-table__row--striped td.el-table__cell) {
  background-color: #f0f2f5;
}

/* 去除表格底部白边 */
:deep(.el-table__inner-wrapper::before) {
  display: none;
}

/* 调整 Tag 标签的柔和背景色 */
.custom-tag {
  border: none;
  font-weight: normal;
}
:deep(.el-tag--success) {
  background-color: #e1f3d8;
  color: #67c23a;
}
:deep(.el-tag--warning) {
  background-color: #faecd8;
  color: #e6a23c;
}

/* 分页器样式：靠右对齐并留出顶部间距 */
.pagination-wrapper {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
  align-items: center;
}
</style>
