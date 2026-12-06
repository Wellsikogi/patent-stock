import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

import LoginView from '@/views/LoginView.vue'
import SignupView from '@/views/SignupView.vue'
import DashboardView from '@/views/DashboardView.vue'
import PatentAnalysisView from '@/views/PatentAnalysisView.vue'
import PatentDetailView from '@/views/PatentDetailView.vue'
import ThemeDetailView from '@/views/ThemeDetailView.vue'
import StockDetailView from '@/views/StockDetailView.vue'
import AIAnalystView from '@/views/AIAnalystView.vue'
import MyPageView from '@/views/MyPageView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', redirect: '/login' },
    { path: '/login', component: LoginView, meta: { public: true } },
    { path: '/signup', component: SignupView, meta: { public: true } },
    { path: '/dashboard', component: DashboardView, meta: { requiresAuth: true } },
    { path: '/patents', component: PatentAnalysisView, meta: { requiresAuth: true } },
    { path: '/patents/:id', component: PatentDetailView, meta: { requiresAuth: true } },
    { path: '/themes/:rank', component: ThemeDetailView, meta: { requiresAuth: true } },
    { path: '/stocks/:code', component: StockDetailView, meta: { requiresAuth: true } },
    { path: '/ai', component: AIAnalystView, meta: { requiresAuth: true } },
    { path: '/mypage', component: MyPageView, meta: { requiresAuth: true } },
  ],
})

router.beforeEach((to) => {
  const authStore = useAuthStore()
  if (to.meta.requiresAuth && !authStore.isLoggedIn) {
    return '/login'
  }
})

export default router
