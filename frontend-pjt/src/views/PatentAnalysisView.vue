<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ArrowLeft } from '@lucide/vue'
import { useAuthStore } from '@/stores/auth'
import { trackThemeClick } from '@/utils/trackClick'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

// recommand 앱의 sector_name과 동일한 6개 주요 분야 + 기타 (backend-pjt/recommand/constants.py 참고)
const SECTORS = ['전기·전자', 'IT 서비스', '제약', '화학', '기계·장비', '운송장비·부품', '기타']
const categories = ['전체', ...SECTORS]
const patents = ref([])
const loading = ref(true)
const selectedCategory = ref('전체')
const keyword = ref('')

async function fetchSectorPatents(sectorName) {
  const res = await fetch(`/api/recommand/sectors/${encodeURIComponent(sectorName)}/patents/`, {
    headers: { Authorization: `Bearer ${authStore.accessToken}` },
  })
  if (!res.ok) return []
  return res.json()
}

async function fetchPatents() {
  loading.value = true
  try {
    if (selectedCategory.value === '전체') {
      const results = await Promise.all(SECTORS.map(fetchSectorPatents))
      patents.value = results.flat()
    } else {
      patents.value = await fetchSectorPatents(selectedCategory.value)
    }
  } catch {
    patents.value = []
  } finally {
    loading.value = false
  }
}

const filteredPatents = computed(() => {
  if (!keyword.value) return patents.value
  const kw = keyword.value.toLowerCase()
  return patents.value.filter(p =>
    (p.invention_title || '').toLowerCase().includes(kw) ||
    (p.applicant_name || '').toLowerCase().includes(kw)
  )
})

watch(selectedCategory, (category) => {
  if (category !== '전체') trackThemeClick(category)
  fetchPatents()
})

onMounted(() => {
  const sector = route.query.sector
  if (sector && categories.includes(sector)) {
    selectedCategory.value = sector
  }
  fetchPatents()
})

function formatDate(d) {
  if (!d) return d
  if (d.includes('-')) return d
  if (d.length < 8) return d
  return `${d.slice(0, 4)}-${d.slice(4, 6)}-${d.slice(6, 8)}`
}
</script>

<template>
  <div class="flex-1 overflow-auto bg-gray-50">
    <div class="max-w-[1600px] mx-auto p-4 sm:p-6 lg:p-8">

      <!-- Header -->
      <div class="flex items-center gap-4 mb-6">
        <button
          @click="router.back()"
          class="w-8 h-8 rounded-lg hover:bg-gray-100 flex items-center justify-center transition-colors"
        >
          <ArrowLeft class="w-5 h-5 text-gray-600" />
        </button>
        <h1 class="text-2xl sm:text-3xl font-bold text-gray-900">분야별 특허 분석</h1>
      </div>

      <!-- Search + Category -->
      <div class="flex flex-col sm:flex-row gap-3 mb-6">
        <input
          v-model="keyword"
          type="text"
          placeholder="키워드 검색"
          class="flex-1 px-4 py-2 border border-gray-200 rounded-full text-sm focus:outline-none focus:border-blue-400"
        />
        <div class="flex gap-2 overflow-x-auto pb-1">
          <button
            v-for="category in categories"
            :key="category"
            @click="selectedCategory = category"
            :class="[
              'px-4 py-2 rounded-full text-sm font-medium whitespace-nowrap transition-colors',
              selectedCategory === category
                ? 'bg-gray-900 text-white'
                : 'bg-white text-gray-600 border border-gray-200 hover:bg-gray-50'
            ]"
          >
            {{ category }}
          </button>
        </div>
      </div>

      <!-- Patent Cards -->
      <div v-if="loading" class="text-center py-10 text-gray-400">로딩 중...</div>
      <div v-else-if="filteredPatents.length === 0" class="text-center py-10 text-gray-400">검색 결과가 없습니다.</div>
      <div v-else class="space-y-3">
        <button
          v-for="patent in filteredPatents"
          :key="patent.id"
          @click="router.push('/patents/' + patent.application_number)"
          class="w-full text-left bg-white rounded-xl p-5 border border-gray-200 hover:border-blue-300 hover:shadow-md transition-all"
        >
          <div class="flex items-start justify-between mb-3">
            <span class="text-xs font-medium text-blue-600 bg-blue-50 px-3 py-1 rounded">
              {{ patent.sector_name }}
            </span>
            <span class="text-sm text-gray-500">{{ formatDate(patent.register_date) }}</span>
          </div>

          <h3 class="text-base font-semibold text-gray-900 mb-3">{{ patent.invention_title }}</h3>

          <div class="flex items-center justify-between">
            <span class="text-sm text-gray-600">{{ patent.applicant_name }}</span>
            <span v-if="patent.matched_stock_name" class="text-xs font-medium text-emerald-600 bg-emerald-50 px-2 py-1 rounded">
              {{ patent.matched_stock_name }}
            </span>
          </div>
        </button>
      </div>

    </div>
  </div>
</template>
