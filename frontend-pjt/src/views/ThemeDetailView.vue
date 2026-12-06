<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, TrendingUp, Activity, FileText, Clock } from '@lucide/vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()

const theme = ref(null)
const loading = ref(true)
const error = ref(false)

const relatedStocks = ref([])
const stocksLoading = ref(false)
const relatedPatents = ref([])
const patentsLoading = ref(false)

onMounted(async () => {
  try {
    const res = await fetch('/api/recommand/sectors/hot/', {
      headers: { Authorization: `Bearer ${authStore.accessToken}` },
    })
    if (!res.ok) throw new Error()
    const list = await res.json()
    const mapped = list.map((t, i) => ({
      rank: i + 1,
      name: t.sector_name,
      score: t.final_hot_score,
      top_stock_name: t.top_stock_name,
      sectorName: t.sector_name,
    }))
    theme.value = mapped.find(t => String(t.rank) === String(route.params.rank)) || null
    if (!theme.value) { error.value = true; return }

    const sectorName = theme.value.sectorName
    const headers = { Authorization: `Bearer ${authStore.accessToken}` }

    stocksLoading.value = true
    patentsLoading.value = true
    const [stocksRes, patentsRes] = await Promise.all([
      fetch(`/api/recommand/sectors/${encodeURIComponent(sectorName)}/stocks/`, { headers }),
      fetch(`/api/recommand/sectors/${encodeURIComponent(sectorName)}/patents/`, { headers }),
    ])
    if (stocksRes.ok) relatedStocks.value = await stocksRes.json()
    if (patentsRes.ok) relatedPatents.value = await patentsRes.json()
  } catch {
    error.value = true
  } finally {
    loading.value = false
    stocksLoading.value = false
    patentsLoading.value = false
  }
})
</script>

<template>
  <div class="flex-1 overflow-auto bg-gray-50">

    <div v-if="loading" class="flex items-center justify-center h-full">
      <p class="text-gray-400">로딩 중...</p>
    </div>

    <div v-else-if="error || !theme" class="flex items-center justify-center h-full">
      <p class="text-gray-500">테마 정보를 찾을 수 없습니다.</p>
    </div>

    <div v-else class="max-w-[1400px] mx-auto p-4 sm:p-6 lg:p-8">

      <!-- Header -->
      <div class="mb-6">
        <button
          @click="router.back()"
          class="flex items-center gap-2 text-gray-600 hover:text-gray-900 mb-4 transition-colors"
        >
          <div class="w-8 h-8 rounded-lg bg-white border border-gray-200 hover:bg-gray-50 flex items-center justify-center">
            <ArrowLeft class="w-4 h-4" />
          </div>
          <span class="text-sm font-medium">대시보드로 돌아가기</span>
        </button>

        <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
          <div class="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
            <div>
              <div class="flex items-center gap-3 mb-2">
                <span class="text-4xl font-bold text-blue-500">#{{ theme.rank }}</span>
                <h1 class="text-2xl sm:text-3xl font-bold text-gray-900">{{ theme.name }}</h1>
              </div>
              <div class="flex items-center gap-4 mt-3">
                <div class="flex items-center gap-2">
                  <Activity class="w-5 h-5 text-yellow-500" />
                  <span class="text-sm text-gray-600">임팩트 점수:</span>
                  <span class="text-lg font-bold text-blue-600">{{ Number(theme.score).toFixed(2) }}</span>
                </div>
                <div class="flex items-center gap-1.5 text-sm text-emerald-600">
                  <TrendingUp class="w-4 h-4" />
                  <span>핫 섹터</span>
                </div>
              </div>
              <p v-if="theme.top_stock_name" class="mt-2 text-sm text-gray-500">대표 종목: {{ theme.top_stock_name }}</p>
            </div>
            <div class="px-4 py-2 bg-emerald-50 text-emerald-700 text-sm font-medium rounded-lg border border-emerald-200 self-start">
              실시간 모니터링 중
            </div>
          </div>
        </div>
      </div>

      <!-- Charts Placeholder -->
      <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
          <h2 class="text-lg font-semibold text-gray-900 mb-4">거래량 추이 (최근 2주)</h2>
          <div class="h-[300px] flex flex-col items-center justify-center gap-3 bg-gray-50 rounded-xl border border-dashed border-gray-200">
            <Clock class="w-8 h-8 text-gray-300" />
            <p class="text-sm text-gray-400 font-medium">데이터 준비 중</p>
            <p class="text-xs text-gray-300">Flink 스트림 파이프라인 연동 예정</p>
          </div>
        </div>

        <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
          <h2 class="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <TrendingUp class="w-5 h-5 text-emerald-600" />
            대표 종목 가격 추이
          </h2>
          <div class="h-[300px] flex flex-col items-center justify-center gap-3 bg-gray-50 rounded-xl border border-dashed border-gray-200">
            <Clock class="w-8 h-8 text-gray-300" />
            <p class="text-sm text-gray-400 font-medium">데이터 준비 중</p>
            <p class="text-xs text-gray-300">주식 가격 API 연동 예정</p>
          </div>
        </div>
      </div>

      <!-- Related Patents -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100 mb-6">
        <h2 class="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <FileText class="w-5 h-5 text-purple-600" />
          관련 특허 정보
        </h2>
        <div v-if="patentsLoading" class="text-center py-10 text-gray-400 text-sm">로딩 중...</div>
        <div v-else-if="relatedPatents.length === 0" class="flex flex-col items-center justify-center py-10 gap-3 bg-gray-50 rounded-xl border border-dashed border-gray-200">
          <Clock class="w-8 h-8 text-gray-300" />
          <p class="text-sm text-gray-400 font-medium">관련 특허 데이터가 없습니다</p>
        </div>
        <div v-else class="divide-y divide-gray-100">
          <div v-for="p in relatedPatents.slice(0, 10)" :key="p.id" class="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-1">
            <div>
              <p class="text-sm font-medium text-gray-900">{{ p.invention_title }}</p>
              <p class="text-xs text-gray-500 mt-0.5">{{ p.applicant_name }} · {{ p.register_date }}</p>
            </div>
            <span v-if="p.matched_stock_name" class="text-xs px-2 py-1 bg-blue-50 text-blue-700 rounded-lg self-start sm:self-auto shrink-0">{{ p.matched_stock_name }}</span>
          </div>
        </div>
      </div>

      <!-- Related Stocks -->
      <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
        <h2 class="text-lg font-semibold text-gray-900 mb-4">관련 종목 현황</h2>
        <div v-if="stocksLoading" class="text-center py-10 text-gray-400 text-sm">로딩 중...</div>
        <div v-else-if="relatedStocks.length === 0" class="flex flex-col items-center justify-center py-10 gap-3 bg-gray-50 rounded-xl border border-dashed border-gray-200">
          <Clock class="w-8 h-8 text-gray-300" />
          <p class="text-sm text-gray-400 font-medium">관련 종목 데이터가 없습니다</p>
        </div>
        <div v-else class="divide-y divide-gray-100">
          <button
            v-for="s in relatedStocks"
            :key="s.stock_code"
            @click="router.push(`/stocks/${s.stock_code}?name=${encodeURIComponent(s.stock_name)}`)"
            class="w-full py-3 flex items-center justify-between text-left hover:bg-gray-50 rounded-lg px-2 transition-colors"
          >
            <div>
              <p class="text-sm font-semibold text-gray-900">{{ s.stock_name }}</p>
              <p class="text-xs text-gray-500">{{ s.stock_code }}</p>
            </div>
            <div class="text-right">
              <p v-if="s.current_price?.price" class="text-sm font-medium text-gray-900">{{ Number(s.current_price.price).toLocaleString() }}원</p>
              <p v-else class="text-sm font-medium text-gray-400">-</p>
              <p class="text-xs text-gray-400">거래대금 {{ (s.trade_value / 100000000).toFixed(0) }}억</p>
            </div>
          </button>
        </div>
      </div>

    </div>
  </div>
</template>
