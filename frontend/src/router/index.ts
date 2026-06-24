import { createRouter, createWebHistory, createWebHashHistory } from 'vue-router'
const router = createRouter({
  history: createWebHashHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: () => import('../views/Main.vue'),
      children: [
        {
          path: '/maincontent',
          name: 'maincontent',
          component: () => import('../views/MainContent/MainContent.vue'),
        },
      ],
    },
    {
      path: '/data-collect',
      name: 'data-collect',
      component: () => import('../views//MainContent/DataCollect.vue'),
    },
    {
      path: '/workspace',
      name: 'agent-workspace',
      component: () => import('../views/AgentWorkspaceView.vue'),
    },
    {
      path: '/article/:id',
      name: 'article-preview',
      component: () => import('../views/ArticlePreviewView.vue'),
    },
    {
      path: '/data-analyse',
      name: 'data-analyse',
      component: () => import('../views/MainContent/DataAnalyse.vue'),
    },
    {
      path: '/visualise',
      name: 'visualise',
      component: () => import('../views/MainContent/Visualise.vue'),
    },
    {
      path: '/datareport',
      name: 'datareport',
      redirect: '/datareport/preview',
      component: () => import('../views/MainContent/DataReport.vue'),
      children: [
        {
          path: '/datareport/preview',
          name: 'datareport-preview',
          component: () => import('../views/MainContent/DataReport.vue'),
        },
        {
          path: '/datareport/history',
          name: 'datareport-history',
          component: () => import('../views/MainContent/DataReport.vue'),
        }
      ]
    },
    {
      path: '/Login',
      name: 'Login',
      component: () => import('../views/LoginRegister.vue'),
    },
    {
      path: '/EmotionAnalyse',
      name: 'EmotionAnalyse',
      component: () => import('../views/EmotionAnalyse.vue'),
    },
    {
      path: '/personalcenter',
      name: 'personalcenter',
      component: () => import('../views/PersonalCenter.vue'),
    },
    {
      path: '/about-zhiyan',
      name: 'about-zhiyan',
      component: () => import('../views/AboutZhiyan.vue'),
    },
    {
      path: '/Register',
      name: 'Register',
      component: () => import('../views/Register.vue'),
    },
    {
      path: '/Analyse',
      name: 'Analyse',
      component: () => import('../views/Analyse/Analyse.vue'),
    },
    {
      path: '/analysis-records/:kbId',
      name: 'AnalysisRecords',
      component: () => import('../views/AnalysisRecords.vue'),
    },
    {
      path: '/adminLogin',
      name: 'adminLogin',
      component: () => import('../views/AdminLogin.vue'),
    },
    {
      path: '/Admin',
      name: 'admin',
      component: () => import('../views/Admin.vue'),
    },
  ],
})

export default router
