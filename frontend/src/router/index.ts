import { createRouter, createWebHistory } from 'vue-router'
import { hasToken } from '@/api/client'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: (to) => (to.hash ? { el: to.hash } : { top: 0 }),
  routes: [
    { path: '/', name: 'home', component: () => import('@/views/Home.vue'), meta: { public: true } },
    { path: '/login', name: 'login', component: () => import('@/views/Login.vue'), meta: { public: true } },
    { path: '/register', name: 'register', component: () => import('@/views/Register.vue'), meta: { public: true } },
    { path: '/dashboard', name: 'dashboard', component: () => import('@/views/Dashboard.vue'), meta: { requiresUser: true } },
    { path: '/gallery', name: 'gallery', component: () => import('@/views/Gallery.vue'), meta: { requiresUser: true } },
    { path: '/upload', name: 'upload', component: () => import('@/views/Upload.vue'), meta: { requiresUser: true } },
    { path: '/editor', name: 'editor', component: () => import('@/views/Editor.vue'), meta: { requiresUser: true } },
    { path: '/search', name: 'search', component: () => import('@/views/Search.vue'), meta: { requiresUser: true } },
    
    // ✅ THE CHAT ROUTE IS NOW INSIDE THE ARRAY
    { path: '/chat', name: 'chat', component: () => import('@/views/Chat.vue'), meta: { requiresUser: true } },
    
    { path: '/profile', name: 'profile', component: () => import('@/views/Profile.vue') },
    {
      path: '/admin',
      component: () => import('@/views/admin/AdminLayout.vue'),
      meta: { requiresAdmin: true },
      children: [
        { path: '', name: 'admin-overview', component: () => import('@/views/admin/AdminOverview.vue') },
        { path: 'users', name: 'admin-users', component: () => import('@/views/admin/AdminUsers.vue') },
        { path: 'nsfw-queue', name: 'admin-nsfw', component: () => import('@/views/admin/NsfwQueue.vue') },
        { path: 'jobs', name: 'admin-jobs', component: () => import('@/views/admin/AdminJobs.vue') },
      ],
    },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFound.vue'), meta: { public: true } },
  ],
})

router.beforeEach((to) => {
  if (to.meta.public) return true
  if (!hasToken()) return { name: 'login', query: { redirect: to.fullPath } }

  const auth = useAuthStore()

  if (to.meta.requiresAdmin && auth.user && !auth.isAdmin) return { name: 'gallery' }
  if (to.meta.requiresUser && auth.user?.role === 'admin') return { name: 'admin-overview' }

  return true
})

export default router