import { useMemo, useState } from 'react'
import { SlidersHorizontal } from 'lucide-react'
import ScreenerFilterPanel from '@/components/ScreenerFilter'
import ScreenerStrategyButtons from '@/components/ScreenerStrategyButtons'
import ScreenerTable from '@/components/ScreenerTable'
import { api } from '@/services/api'
import { useScreenerStore } from '@/stores/screenerStore'
import { mergeStrategyFilter } from '@/utils/screener'
import type { ScreenerFilter, ScreenerResultItem, ScreenerStrategy } from '@/types'

const GS_ORDER: Record<string, number> = { G: 0, G_zone: 1, S: 2, S_zone: 3 }

const CHINEXT_PREFIX = ['300', '301']
const STAR_PREFIX = ['688']
const MAIN_PREFIX = ['600', '601', '603', '605', '000', '001', '002', '003']

function marketOf(symbol: string): string {
    const code = (symbol || '').split('.')[0]
    const p = code.slice(0, 3)
    if (CHINEXT_PREFIX.includes(p)) return 'chinext'
    if (STAR_PREFIX.includes(p)) return 'star'
    if (MAIN_PREFIX.includes(p)) return 'main'
    return 'other'
}

function matchFilter(r: ScreenerResultItem, f: ScreenerFilter): boolean {
    if (f.markets && f.markets.length > 0) {
        if (!f.markets.includes(marketOf(r.symbol))) return false
    }
    if (f.market_cap_min != null && (r.market_cap == null || r.market_cap < f.market_cap_min)) return false
    if (f.market_cap_max != null && (r.market_cap == null || r.market_cap > f.market_cap_max)) return false
    if (f.position_zones && f.position_zones.length > 0) {
        const hit = (r.position_zone && f.position_zones.includes(r.position_zone))
            || (r.position_transition && f.position_zones.includes(r.position_transition))
        if (!hit) return false
    }
    if (f.gs_signal) {
        const gs = r.gs_status
        if (f.gs_signal === 'G_zone') {
            if (gs !== 'G' && gs !== 'G_zone') return false
        } else if (f.gs_signal === 'S_zone') {
            if (gs !== 'S' && gs !== 'S_zone') return false
        } else if (gs !== f.gs_signal) {
            return false
        }
    }
    if (f.weekly_gs_signal) {
        const wgs = r.weekly_gs_status
        if (f.weekly_gs_signal === 'G_zone') {
            if (wgs !== 'G' && wgs !== 'G_zone') return false
        } else if (f.weekly_gs_signal === 'S_zone') {
            if (wgs !== 'S' && wgs !== 'S_zone') return false
        } else if (wgs !== f.weekly_gs_signal) {
            return false
        }
    }
    if (f.orbit_status && f.orbit_status.length > 0) {
        if (!r.orbit_status || !f.orbit_status.includes(r.orbit_status)) return false
    }
    if (f.decision_status && r.decision_status !== f.decision_status) return false
    if (f.bull_status && r.bull_status !== f.bull_status) return false
    if (f.trend_status && r.trend_status !== f.trend_status) return false
    if (f.radar_wave_min != null && (r.radar_wave == null || r.radar_wave < f.radar_wave_min)) return false
    if (f.radar_wave_max != null && (r.radar_wave == null || r.radar_wave > f.radar_wave_max)) return false
    if (f.position_index_min != null && (r.position_index == null || r.position_index < f.position_index_min)) return false
    if (f.position_index_max != null && (r.position_index == null || r.position_index > f.position_index_max)) return false
    if (f.orbit_dist_min != null && (r.orbit_dist == null || r.orbit_dist < f.orbit_dist_min)) return false
    if (f.orbit_dist_max != null && (r.orbit_dist == null || r.orbit_dist > f.orbit_dist_max)) return false
    if (f.box_slope_min != null && (r.box_slope == null || r.box_slope < f.box_slope_min)) return false
    if (f.box_slope_max != null && (r.box_slope == null || r.box_slope > f.box_slope_max)) return false
    if (f.box_r2_max != null && (r.box_r2 == null || r.box_r2 > f.box_r2_max)) return false
    if (f.box_ratio_min != null && (r.box_ratio == null || r.box_ratio < f.box_ratio_min)) return false
    if (f.box_ratio_max != null && (r.box_ratio == null || r.box_ratio > f.box_ratio_max)) return false
    if (f.box_vol_min != null && (r.box_vol == null || r.box_vol < f.box_vol_min)) return false
    if (f.box_vol_max != null && (r.box_vol == null || r.box_vol > f.box_vol_max)) return false
    if (f.box_mdd_min != null && (r.box_mdd == null || r.box_mdd < f.box_mdd_min)) return false
    if (f.box_mdd_max != null && (r.box_mdd == null || r.box_mdd > f.box_mdd_max)) return false
    if (f.box_above250_min != null && (r.box_above250 == null || r.box_above250 < f.box_above250_min)) return false
    if (f.box_above250_max != null && (r.box_above250 == null || r.box_above250 > f.box_above250_max)) return false
    if (f.box_lift_min != null && (r.box_lift == null || r.box_lift < f.box_lift_min)) return false
    if (f.box_touch_min != null && (r.box_touch_top == null || r.box_touch_top < f.box_touch_min || r.box_touch_bot == null || r.box_touch_bot < f.box_touch_min)) return false
    if (f.box_amt60_min != null && (r.box_amt60 == null || r.box_amt60 < f.box_amt60_min)) return false
    if (f.box_s120_min != null && (r.box_s120 == null || r.box_s120 < f.box_s120_min)) return false
    if (f.box_dd4_min != null && (r.box_dd4 == null || r.box_dd4 < f.box_dd4_min)) return false
    if (f.box_negr_max != null && (r.box_negr == null || r.box_negr > f.box_negr_max)) return false
    if (f.box_low_center_min != null && (r.box_low_center == null || r.box_low_center < f.box_low_center_min)) return false
    if (f.box_position_min != null && (r.box_position == null || r.box_position < f.box_position_min)) return false
    if (f.box_position_max != null && (r.box_position == null || r.box_position > f.box_position_max)) return false
    if (f.box_pos250_min != null && (r.box_pos250 == null || r.box_pos250 < f.box_pos250_min)) return false
    if (f.box_pos250_max != null && (r.box_pos250 == null || r.box_pos250 > f.box_pos250_max)) return false
    if (f.box_room_min != null && (r.box_room == null || r.box_room < f.box_room_min)) return false
    if (f.box_cross_min != null && (r.box_cross == null || r.box_cross < f.box_cross_min)) return false
    if (f.box_avg_run_max != null && (r.box_avg_run == null || r.box_avg_run > f.box_avg_run_max)) return false
    if (f.box_top250_min != null && (r.box_top250 == null || r.box_top250 < f.box_top250_min)) return false
    return true
}

export default function Screener() {
    const storeFilter = useScreenerStore(s => s.filter)
    const allResults = useScreenerStore(s => s.allResults)
    const serverCandidates = useScreenerStore(s => s.totalCandidates)
    const serverElapsed = useScreenerStore(s => s.elapsedMs)
    const dataDate = useScreenerStore(s => s.dataDate)
    const setFilterStore = useScreenerStore(s => s.setFilter)
    const setResultsStore = useScreenerStore(s => s.setResults)
    const clearResultsStore = useScreenerStore(s => s.clearResults)

    const [loading, setLoading] = useState(false)
    const [error, setError] = useState('')

    const filteredResults = useMemo(() => {
        const filtered = allResults.filter(r => matchFilter(r, storeFilter))
        if (storeFilter.strategy === 'e') {
            // 箱体股池：按箱内位置升序（近箱底优先），无箱体数据的排最后
            return filtered.sort((a, b) => (a.box_position ?? 101) - (b.box_position ?? 101))
        }
        return filtered.sort((a, b) => (GS_ORDER[a.gs_status ?? ''] ?? 4) - (GS_ORDER[b.gs_status ?? ''] ?? 4))
    }, [allResults, storeFilter])

    const handleSearch = async () => {
        if (!storeFilter.date) {
            setError('请先选择日期')
            return
        }
        setLoading(true)
        setError('')
        try {
            const req: ScreenerFilter = {}
            if (storeFilter.date) {
                req.date = storeFilter.date
            }
            if (storeFilter.market_cap_min != null || storeFilter.market_cap_max != null) {
                req.market_cap_min = storeFilter.market_cap_min
                req.market_cap_max = storeFilter.market_cap_max
            }
            const resp = await api.screener(req as ScreenerFilter)
            setResultsStore(resp.results, resp.total_candidates, resp.elapsed_ms, resp.data_date)
        } catch (e: any) {
            setError(e?.message || '筛选失败，请检查网络或筛选条件')
        } finally {
            setLoading(false)
        }
    }

    const handleClear = () => {
        setFilterStore({})
        clearResultsStore()
        setError('')
    }

    const handleStrategySelect = (strategy: ScreenerStrategy) => {
        // 仅保留搜索范围维度，信号维度整体替换（否则切换策略时残留字段会叠加成空集）
        setFilterStore(mergeStrategyFilter(storeFilter, strategy))
        // 还没抓过结果时，触发一次搜索（需要已选日期）
        if (allResults.length === 0) {
            handleSearch()
        }
    }

    return (
        <div className="space-y-4">
            <div className="flex items-center gap-2">
                <SlidersHorizontal className="w-5 h-5 text-blue-500" />
                <h1 className="text-lg font-semibold text-slate-800 dark:text-slate-200">选股神器</h1>
            </div>

            <div className="flex flex-col lg:flex-row gap-4">
                <div className="lg:w-64 shrink-0">
                    <div className="card lg:sticky lg:top-20 max-h-none lg:max-h-[calc(100vh-8rem)] overflow-y-auto">
                        <ScreenerStrategyButtons
                            active={storeFilter.strategy}
                            loading={loading}
                            onSelect={handleStrategySelect}
                        />
                        <ScreenerFilterPanel
                            filter={storeFilter}
                            onChange={setFilterStore}
                            onSearch={handleSearch}
                            onClear={handleClear}
                            loading={loading}
                        />
                    </div>
                </div>

                <div className="flex-1 min-w-0">
                    {loading && (
                        <div className="card flex items-center justify-center py-16">
                            <div className="flex flex-col items-center gap-2">
                                <div className="w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
                                <span className="text-sm text-slate-500">正在计算指标...</span>
                            </div>
                        </div>
                    )}

                    {error && (
                        <div className="card text-center py-8 text-red-500">{error}</div>
                    )}

                    {!loading && !error && allResults.length === 0 && (
                        <div className="card text-center py-16 text-slate-400 dark:text-slate-500">
                            <SlidersHorizontal className="w-12 h-12 mx-auto mb-3 opacity-30" />
                            <div>设置市值范围后点击"开始筛选"</div>
                        </div>
                    )}

                    {!loading && allResults.length > 0 && (
                        <ScreenerTable
                            results={filteredResults}
                            totalCandidates={serverCandidates}
                            totalFiltered={filteredResults.length}
                            elapsedMs={serverElapsed}
                            dataDate={dataDate}
                        />
                    )}
                </div>
            </div>
        </div>
    )
}
