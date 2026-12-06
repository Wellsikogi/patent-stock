import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref(localStorage.getItem('access_token') || '')
  const userName = ref(localStorage.getItem('username') || '')

  const isLoggedIn = computed(() => !!accessToken.value)

  function login(token, name) {
    accessToken.value = token
    userName.value = name
    localStorage.setItem('access_token', token)
    localStorage.setItem('username', name)
  }

  function logout() {
    accessToken.value = ''
    userName.value = ''
    localStorage.removeItem('access_token')
    localStorage.removeItem('username')
  }

  return { isLoggedIn, userName, accessToken, login, logout }
})
