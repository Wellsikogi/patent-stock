<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  User, ArrowLeft, Edit3, Star, Lock, ChevronRight,
  Check, X, Shield, LogOut, Camera
} from '@lucide/vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()

const fieldOptions = [
  { value: '전기·전자', label: '전기·전자', emoji: '💡' },
  { value: 'IT 서비스', label: 'IT 서비스', emoji: '🤖' },
  { value: '제약', label: '제약', emoji: '🧬' },
  { value: '화학', label: '화학', emoji: '⚗️' },
  { value: '기계·장비', label: '기계·장비', emoji: '⚙️' },
  { value: '운송장비·부품', label: '운송장비·부품', emoji: '🚗' },
]

const userName = ref(authStore.userName)
const userEmail = ref('')
const interests = ref([])

onMounted(async () => {
  try {
    const res = await fetch('/api/users/profile/', {
      headers: { Authorization: `Bearer ${authStore.accessToken}` },
    })
    if (res.ok) {
      const data = await res.json()
      userName.value = data.username || authStore.userName
      userEmail.value = data.email || ''
      interests.value = data.interests || []
    }
  } catch {
    // 네트워크 오류 시 기본값 유지
  }
})

const activeModal = ref(null)
const tempName = ref('')
const tempEmail = ref('')
const tempInterests = ref([])
const interestsSaving = ref(false)
const interestsError = ref('')

function getFieldLabel(value) {
  return fieldOptions.find(f => f.value === value)?.label ?? value
}
function getFieldEmoji(value) {
  return fieldOptions.find(f => f.value === value)?.emoji ?? '📌'
}

function openEditProfile() {
  tempName.value = userName.value
  tempEmail.value = userEmail.value
  activeModal.value = 'editProfile'
}

function openEditInterests() {
  tempInterests.value = [...interests.value]
  activeModal.value = 'editInterests'
}

function toggleTempInterest(value) {
  if (tempInterests.value.includes(value)) {
    tempInterests.value = tempInterests.value.filter(i => i !== value)
  } else if (tempInterests.value.length < 3) {
    tempInterests.value.push(value)
  }
}

function saveProfile() {
  if (tempName.value.trim()) userName.value = tempName.value.trim()
  if (tempEmail.value.trim()) userEmail.value = tempEmail.value.trim()
  activeModal.value = null
}

async function saveInterests() {
  if (tempInterests.value.length < 1) return
  interestsSaving.value = true
  interestsError.value = ''
  try {
    const res = await fetch('/api/users/profile/', {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${authStore.accessToken}`,
      },
      body: JSON.stringify({ interests: tempInterests.value }),
    })
    if (!res.ok) throw new Error()
    interests.value = [...tempInterests.value]
    activeModal.value = null
  } catch {
    interestsError.value = '저장에 실패했습니다. 다시 시도해주세요.'
  } finally {
    interestsSaving.value = false
  }
}

function handleLogout() {
  authStore.logout()
  router.push('/login')
}

const settingsMenu = computed(() => [
  { key: 'editProfile', icon: Edit3, iconColor: 'text-blue-500', bg: 'bg-blue-50', label: '회원정보 수정', sub: '이름, 이메일 변경', action: openEditProfile },
  { key: 'changePassword', icon: Lock, iconColor: 'text-purple-500', bg: 'bg-purple-50', label: '비밀번호 변경', sub: '보안을 위해 주기적으로 변경하세요', action: () => activeModal.value = 'changePassword' },
  { key: 'privacy', icon: Shield, iconColor: 'text-gray-500', bg: 'bg-gray-100', label: '개인정보 처리방침', sub: '데이터 수집 및 이용 안내', action: () => {} },
])

</script>

<template>
  <div class="flex-1 overflow-auto bg-gray-50">
    <!-- Header -->
    <div class="sticky top-0 z-10 bg-white border-b border-gray-100">
      <div class="max-w-2xl mx-auto px-4 sm:px-6 h-14 flex items-center gap-3">
        <button
          @click="router.back()"
          class="w-9 h-9 rounded-lg hover:bg-gray-100 flex items-center justify-center transition-colors"
        >
          <ArrowLeft class="w-5 h-5 text-gray-600" />
        </button>
        <span class="font-semibold text-gray-900">마이페이지</span>
      </div>
    </div>

    <div class="max-w-2xl mx-auto px-4 sm:px-6 py-6 space-y-5">

      <!-- Profile Card -->
      <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
        <div class="h-24 bg-gradient-to-r from-blue-500 via-blue-600 to-emerald-500 relative">
          <div class="absolute inset-0 opacity-20"
            style="background-image: radial-gradient(circle at 20% 50%, white 1px, transparent 1px), radial-gradient(circle at 80% 20%, white 1px, transparent 1px); background-size: 40px 40px"
          />
        </div>
        <div class="px-6 pb-6">
          <div class="flex items-end justify-between -mt-10 mb-4">
            <div class="relative">
              <div class="w-20 h-20 rounded-2xl bg-gradient-to-br from-gray-700 to-gray-900 border-4 border-white flex items-center justify-center shadow-md">
                <User class="w-10 h-10 text-white" />
              </div>
              <button class="absolute -bottom-1 -right-1 w-7 h-7 bg-blue-500 rounded-full flex items-center justify-center border-2 border-white hover:bg-blue-600 transition-colors">
                <Camera class="w-3.5 h-3.5 text-white" />
              </button>
            </div>
            <button
              @click="openEditProfile"
              class="flex items-center gap-1.5 px-4 py-2 rounded-lg border border-gray-200 text-gray-600 hover:bg-gray-50 transition-colors text-sm"
            >
              <Edit3 class="w-3.5 h-3.5" />
              <span>프로필 수정</span>
            </button>
          </div>
          <div>
            <h2 class="text-xl font-bold text-gray-900">{{ userName }}</h2>
            <p :class="['text-sm mt-0.5', userEmail ? 'text-gray-500' : 'text-gray-300 italic']">
              {{ userEmail || '이메일 정보가 없습니다' }}
            </p>
          </div>
        </div>
      </div>

      <!-- Interests -->
      <div class="bg-white rounded-2xl border border-gray-100 shadow-sm p-6">
        <div class="flex items-center justify-between mb-4">
          <div class="flex items-center gap-2">
            <div class="w-8 h-8 rounded-lg bg-blue-50 flex items-center justify-center">
              <Star class="w-4 h-4 text-blue-600" />
            </div>
            <span class="font-semibold text-gray-900">관심 분야</span>
          </div>
          <button
            @click="openEditInterests"
            class="flex items-center gap-1.5 text-sm text-blue-600 hover:text-blue-700 font-medium transition-colors"
          >
            <Edit3 class="w-3.5 h-3.5" />
            수정
          </button>
        </div>
        <div v-if="interests.length" class="flex gap-3">
          <div
            v-for="interest in interests"
            :key="interest"
            class="flex-1 flex flex-col items-center gap-2 py-4 rounded-xl bg-gradient-to-br from-blue-50 to-indigo-50 border border-blue-100"
          >
            <span class="text-2xl">{{ getFieldEmoji(interest) }}</span>
            <span class="text-sm font-medium text-blue-700">{{ getFieldLabel(interest) }}</span>
          </div>
        </div>
        <p v-else class="text-sm text-gray-400 py-3">설정된 관심 분야가 없습니다.</p>
        <p class="text-xs text-gray-400 mt-3">관심 분야 기반으로 맞춤 종목을 추천해드립니다.</p>
      </div>

      <!-- Settings Menu -->
      <div class="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
        <div class="px-6 pt-5 pb-2">
          <span class="text-xs font-semibold text-gray-400 uppercase tracking-wider">계정 설정</span>
        </div>
        <button
          v-for="item in settingsMenu"
          :key="item.key"
          @click="item.action"
          class="w-full flex items-center gap-4 px-6 py-4 hover:bg-gray-50 transition-colors border-t border-gray-50 first:border-t-0"
        >
          <div :class="['w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0', item.bg]">
            <component :is="item.icon" :class="['w-4 h-4', item.iconColor]" />
          </div>
          <div class="flex-1 text-left">
            <div class="text-sm font-medium text-gray-900">{{ item.label }}</div>
            <div class="text-xs text-gray-400 mt-0.5">{{ item.sub }}</div>
          </div>
          <ChevronRight class="w-4 h-4 text-gray-300" />
        </button>
      </div>

      <!-- Logout -->
      <button
        @click="handleLogout"
        class="w-full flex items-center justify-center gap-2 py-3.5 rounded-xl border border-red-100 text-red-500 hover:bg-red-50 transition-colors text-sm font-medium"
      >
        <LogOut class="w-4 h-4" />
        로그아웃
      </button>

      <p class="text-center text-xs text-gray-300 pb-2">PATI v1.0.0 · © 2024 PATI Inc.</p>
    </div>

    <!-- Modal: Edit Profile -->
    <Teleport to="body">
      <div v-if="activeModal === 'editProfile'" class="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-4">
        <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="activeModal = null" />
        <div class="relative w-full max-w-sm bg-white rounded-2xl shadow-xl overflow-hidden">
          <button @click="activeModal = null" class="absolute top-4 right-4 w-7 h-7 rounded-full bg-gray-100 hover:bg-gray-200 flex items-center justify-center transition-colors">
            <X class="w-3.5 h-3.5 text-gray-500" />
          </button>
          <div class="p-6">
            <h3 class="font-semibold text-gray-900 mb-5">회원정보 수정</h3>
            <div class="space-y-4">
              <div>
                <label class="block text-xs font-medium text-gray-500 mb-1.5">이름</label>
                <input v-model="tempName" type="text" class="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30 focus:border-blue-400" placeholder="이름을 입력하세요" />
              </div>
              <div>
                <label class="block text-xs font-medium text-gray-500 mb-1.5">이메일</label>
                <input v-model="tempEmail" type="email" class="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30 focus:border-blue-400" placeholder="이메일을 입력하세요" />
              </div>
            </div>
            <div class="flex gap-2 mt-6">
              <button @click="activeModal = null" class="flex-1 py-2.5 rounded-xl border border-gray-200 text-sm text-gray-600 hover:bg-gray-50 transition-colors">취소</button>
              <button @click="saveProfile" class="flex-1 py-2.5 rounded-xl bg-blue-500 text-white text-sm font-medium hover:bg-blue-600 transition-colors">저장</button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Modal: Edit Interests -->
    <Teleport to="body">
      <div v-if="activeModal === 'editInterests'" class="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-4">
        <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="activeModal = null" />
        <div class="relative w-full max-w-sm bg-white rounded-2xl shadow-xl overflow-hidden">
          <button @click="activeModal = null" class="absolute top-4 right-4 w-7 h-7 rounded-full bg-gray-100 hover:bg-gray-200 flex items-center justify-center transition-colors">
            <X class="w-3.5 h-3.5 text-gray-500" />
          </button>
          <div class="p-6">
            <h3 class="font-semibold text-gray-900 mb-1">관심 분야 수정</h3>
            <p class="text-xs text-gray-400 mb-5">최대 3개 선택 ({{ tempInterests.length }}/3)</p>
            <div class="grid grid-cols-2 gap-2">
              <button
                v-for="field in fieldOptions"
                :key="field.value"
                @click="toggleTempInterest(field.value)"
                :disabled="!tempInterests.includes(field.value) && tempInterests.length >= 3"
                :class="[
                  'flex items-center gap-2.5 px-3.5 py-3 rounded-xl border text-sm transition-all',
                  tempInterests.includes(field.value)
                    ? 'border-blue-400 bg-blue-50 text-blue-700 font-medium'
                    : (!tempInterests.includes(field.value) && tempInterests.length >= 3)
                    ? 'border-gray-100 bg-gray-50 text-gray-300 cursor-not-allowed'
                    : 'border-gray-200 hover:border-blue-200 hover:bg-blue-50/50 text-gray-700'
                ]"
              >
                <span class="text-base">{{ field.emoji }}</span>
                <span class="flex-1 text-left">{{ field.label }}</span>
                <Check v-if="tempInterests.includes(field.value)" class="w-3.5 h-3.5 text-blue-500 flex-shrink-0" />
              </button>
            </div>
            <p v-if="interestsError" class="mt-3 text-xs text-red-500 text-center">{{ interestsError }}</p>
            <div class="flex gap-2 mt-5">
              <button @click="activeModal = null" :disabled="interestsSaving" class="flex-1 py-2.5 rounded-xl border border-gray-200 text-sm text-gray-600 hover:bg-gray-50 disabled:opacity-40 transition-colors">취소</button>
              <button @click="saveInterests" :disabled="tempInterests.length < 1 || interestsSaving" class="flex-1 py-2.5 rounded-xl bg-blue-500 text-white text-sm font-medium hover:bg-blue-600 disabled:opacity-40 disabled:cursor-not-allowed transition-colors">
                {{ interestsSaving ? '저장 중...' : '저장' }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- Modal: Change Password -->
    <Teleport to="body">
      <div v-if="activeModal === 'changePassword'" class="fixed inset-0 z-50 flex items-end sm:items-center justify-center p-4">
        <div class="absolute inset-0 bg-black/40 backdrop-blur-sm" @click="activeModal = null" />
        <div class="relative w-full max-w-sm bg-white rounded-2xl shadow-xl overflow-hidden">
          <button @click="activeModal = null" class="absolute top-4 right-4 w-7 h-7 rounded-full bg-gray-100 hover:bg-gray-200 flex items-center justify-center transition-colors">
            <X class="w-3.5 h-3.5 text-gray-500" />
          </button>
          <div class="p-6">
            <h3 class="font-semibold text-gray-900 mb-5">비밀번호 변경</h3>
            <div class="space-y-4">
              <div v-for="label in ['현재 비밀번호', '새 비밀번호', '새 비밀번호 확인']" :key="label">
                <label class="block text-xs font-medium text-gray-500 mb-1.5">{{ label }}</label>
                <input type="password" class="w-full px-4 py-2.5 rounded-xl border border-gray-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30 focus:border-blue-400" placeholder="비밀번호를 입력하세요" />
              </div>
            </div>
            <div class="flex gap-2 mt-6">
              <button @click="activeModal = null" class="flex-1 py-2.5 rounded-xl border border-gray-200 text-sm text-gray-600 hover:bg-gray-50 transition-colors">취소</button>
              <button @click="activeModal = null" class="flex-1 py-2.5 rounded-xl bg-blue-500 text-white text-sm font-medium hover:bg-blue-600 transition-colors">변경</button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>

  </div>
</template>
