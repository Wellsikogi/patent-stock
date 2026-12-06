import { useAuthStore } from '@/stores/auth'

// 분야 클릭(핫 테마 랭킹 카드, 분야별 특허 분석 탭)을 백엔드로 보낸다.
// users.ClickEventView가 Kafka로 전달 -> consume_clicks가 UserClickLog에 집계 ->
// /api/users/profile/의 interest_scores가 이 값을 반영한다.
// 추천 흐름을 막으면 안 되므로 결과를 기다리지 않고(await 없이) 실패해도 무시한다.
export function trackThemeClick(themeName) {
  if (!themeName) return
  const authStore = useAuthStore()
  fetch('/api/users/clicks/', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${authStore.accessToken}`,
    },
    body: JSON.stringify({ theme_name: themeName }),
  }).catch(() => {})
}
