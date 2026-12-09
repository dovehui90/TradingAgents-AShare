import type { ScreenerFilter } from '@/types'

// 切换一键策略时，仅保留「搜索范围」维度（日期/市值/板块/市场），
// 信号维度整体替换为新策略的 filters，避免上一次策略的字段残留与新策略叠加成空集。
const SCOPE_KEYS: (keyof ScreenerFilter)[] = ['date', 'market_cap_min', 'market_cap_max', 'board_symbols', 'markets']

export function mergeStrategyFilter(
    current: ScreenerFilter,
    strategy: { key: string; filters: ScreenerFilter },
): ScreenerFilter {
    const scope: ScreenerFilter = {}
    for (const key of SCOPE_KEYS) {
        const value = current[key]
        if (value !== undefined && value !== null) {
            ;(scope as Record<string, unknown>)[key] = value
        }
    }
    return { ...scope, ...strategy.filters, strategy: strategy.key }
}
