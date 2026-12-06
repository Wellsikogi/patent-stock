<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Activity, TrendingUp, Clock } from '@lucide/vue'
import { useAuthStore } from '@/stores/auth'
import { trackThemeClick } from '@/utils/trackClick'

const router = useRouter()
const authStore = useAuthStore()

const themes = ref([])
const themesLoading = ref(true)
const themesError = ref(false)

const recStocks = ref([])
const recSectorNames = ref([])
const recLoading = ref(true)

function goToTheme(themeName) {
  trackThemeClick(themeName)
  router.push('/patents?sector=' + encodeURIComponent(themeName))
}

// 점수 비율대로 분야별 추천 슬롯 수를 나눈다(최소 1개씩, 합계는 total 고정).
function allocateSlots(scores, total = 6) {
  const n = scores.length
  if (n === 0) return []
  const sum = scores.reduce((a, b) => a + b, 0) || n
  const counts = scores.map((s) => Math.max(1, Math.round((s / sum) * total)))
  let diff = total - counts.reduce((a, b) => a + b, 0)
  const orderDesc = [...counts.keys()].sort((a, b) => scores[b] - scores[a])
  let i = 0
  while (diff !== 0 && i < 100) {
    const idx = orderDesc[i % n]
    if (diff > 0) { counts[idx]++; diff-- }
    else if (counts[idx] > 1) { counts[idx]--; diff++ }
    i++
  }
  return counts
}

onMounted(async () => {
  const headers = { Authorization: `Bearer ${authStore.accessToken}` }

  // 핫 테마 랭킹
  try {
    const res = await fetch('/api/recommand/sectors/hot/', { headers })
    if (!res.ok) throw new Error()
    const list = await res.json()
    themes.value = list.map((t, i) => ({
      rank: i + 1,
      name: t.sector_name,
      score: t.final_hot_score,
      top_stock_name: t.top_stock_name,
    }))
  } catch {
    themesError.value = true
  } finally {
    themesLoading.value = false
  }

  // 맞춤 종목 추천: 관심분야 선택 + 클릭 로그로 합산한 점수(interest_scores)로
  // 분야별 추천 비중을 정한다(점수 높은 분야가 슬롯을 더 많이 가져감).
  try {
    const profileRes = await fetch('/api/users/profile/', { headers })
    if (!profileRes.ok) console.warn('[추천] 프로필 조회 실패:', profileRes.status)
    const profile = profileRes.ok ? await profileRes.json() : {}
    const interestScores = profile.interest_scores || []

    // 점수가 하나도 없으면(선택도, 클릭도 없는 신규 유저) 1위 핫 테마로 대체
    const targetSectors = interestScores.length > 0
      ? interestScores.map((s) => s.theme_name)
      : [themes.value[0]?.name].filter(Boolean)
    const weights = interestScores.length > 0
      ? interestScores.map((s) => s.score)
      : [1]
    if (targetSectors.length === 0) { recLoading.value = false; return }

    recSectorNames.value = targetSectors
    const results = await Promise.all(
      targetSectors.map(async (sector) => {
        const stockUrl = `/api/recommand/sectors/${encodeURIComponent(sector)}/stocks/`
        const stockRes = await fetch(stockUrl, { headers })
        console.log('[추천] stocks 응답 상태:', stockRes.status, stockUrl)
        if (!stockRes.ok) { console.error('[추천] stocks 조회 실패:', stockRes.status); return [] }
        return stockRes.json()
      })
    )
    // 분야별 거래대금 차이가 커서 그냥 합쳐 정렬하면 한 분야가 6개를 다 차지한다.
    // 점수 비율대로 분야별 슬롯 수를 먼저 정하고, 그 안에서 거래대금 상위만 채운다.
    const slotCounts = allocateSlots(weights, 6)
    const trimmed = results.map((list, i) =>
      [...list].sort((a, b) => b.trade_value - a.trade_value).slice(0, slotCounts[i])
    )
    recStocks.value = trimmed.flat()
  } catch (e) {
    console.error('[추천] 예외 발생:', e)
  } finally {
    recLoading.value = false
  }
})
</script>

<template>
  <div class="flex-1 overflow-auto bg-gray-50 p-4 sm:p-6 lg:p-8 space-y-6">

    <!-- Hot Theme Ranking -->
    <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
        <div class="flex items-center gap-2">
          <Activity class="w-5 h-5 text-yellow-500" />
          <h2 class="text-base sm:text-lg font-semibold text-gray-900">실시간 핫 테마 랭킹 (Impact Score)</h2>
        </div>
      </div>

      <div v-if="themesLoading" class="text-center py-10 text-gray-400">데이터 로딩 중...</div>
      <div v-else-if="themesError" class="text-center py-10 text-gray-400">데이터를 불러오지 못했습니다.</div>
      <div v-else-if="themes.length === 0" class="text-center py-10 text-gray-400">아직 집계된 테마 데이터가 없습니다.</div>
      <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <button
          v-for="theme in themes"
          :key="theme.rank"
          @click="goToTheme(theme.name)"
          class="w-full text-left bg-gradient-to-br from-gray-50 to-white border border-gray-200 rounded-xl p-5 hover:shadow-md hover:border-blue-300 transition-all cursor-pointer"
        >
          <div class="text-4xl font-bold text-blue-500 mb-3">{{ theme.rank }}</div>
          <h3 class="text-sm sm:text-base font-semibold text-gray-900 mb-3 min-h-[2.5rem] sm:min-h-[3rem]">
            {{ theme.name }}
          </h3>
          <div class="inline-flex items-center gap-1 px-3 py-1 bg-blue-100 text-blue-700 rounded-lg mb-3">
            <span class="text-sm font-medium">점수: {{ Number(theme.score).toFixed(2) }}</span>
          </div>
          <div class="text-sm text-gray-600 mb-4">{{ theme.top_stock_name }}</div>
          <div class="flex items-center gap-1.5 text-xs text-emerald-600">
            <TrendingUp class="w-4 h-4" />
            <span>핫 섹터</span>
          </div>
        </button>
      </div>
    </div>

    <!-- Stock Recommendations -->
    <div class="bg-white rounded-2xl p-6 shadow-sm border border-gray-100">
      <div class="flex items-center justify-between mb-6">
        <h2 class="text-lg font-semibold text-gray-900">맞춤 종목 추천</h2>
        <span v-if="recSectorNames.length" class="text-xs px-3 py-1 bg-blue-50 text-blue-700 rounded-full border border-blue-100">
          {{ recSectorNames.join(', ') }} 분야
        </span>
      </div>

      <div v-if="recLoading" class="text-center py-10 text-gray-400 text-sm">로딩 중...</div>
      <div v-else-if="recStocks.length === 0" class="flex flex-col items-center justify-center py-12 gap-3 bg-gray-50 rounded-xl border border-dashed border-gray-200">
        <Clock class="w-8 h-8 text-gray-300" />
        <p class="text-sm text-gray-400 font-medium">추천 종목 데이터가 없습니다</p>
        <p class="text-xs text-gray-300">관심 분야를 설정하면 맞춤 종목이 표시됩니다</p>
      </div>
      <div v-else class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <button
          v-for="s in recStocks.slice(0, 6)"
          :key="s.stock_code"
          @click="router.push(`/stocks/${s.stock_code}?name=${encodeURIComponent(s.stock_name)}`)"
          class="w-full text-left bg-gradient-to-br from-gray-50 to-white border border-gray-200 rounded-xl p-4 hover:shadow-md hover:border-blue-200 transition-all"
        >
          <div class="flex items-start justify-between mb-2">
            <div>
              <p class="text-sm font-semibold text-gray-900">{{ s.stock_name }}</p>
              <p class="text-xs text-gray-400">{{ s.stock_code }}</p>
            </div>
            <TrendingUp class="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
          </div>
          <div class="mb-2">
            <p class="text-xs text-gray-400 mb-0.5">현재가</p>
            <p v-if="s.current_price?.price" class="text-base font-bold text-gray-900">
              {{ Number(s.current_price.price).toLocaleString() }}원
            </p>
            <p v-else class="text-base font-bold text-gray-400">-</p>
          </div>
          <div class="flex justify-between text-xs text-gray-400">
            <span>전일 누적 거래대금 {{ (s.trade_value / 100000000).toFixed(0) }}억</span>
            <span v-if="s.current_price?.volume">
              거래량 {{ Number(s.current_price.volume).toLocaleString() }}
            </span>
          </div>
        </button>
      </div>

      <p class="mt-6 text-xs text-gray-400 text-center">
        본 플랫폼에서 제공하는 정보는 투자 참고용이며, 투자의 최종 판단과 책임은 전적으로 투자자 본인에게 있습니다.
      </p>
    </div>

  </div>
</template>
