import { describe, expect, it } from 'vitest'

import { mergeStrategyFilter } from '@/utils/screener'

describe('mergeStrategyFilter', () => {
    it('preserves search-scope fields (date / market_cap / markets / board_symbols)', () => {
        const current = { date: '2026-12-08', market_cap_min: 10, market_cap_max: 500, markets: ['main'], board_symbols: ['600089.SH'] }
        const merged = mergeStrategyFilter(current, { key: 'shallow', filters: { weekly_gs_signal: 'G_zone' } })
        expect(merged.date).toBe('2026-12-08')
        expect(merged.market_cap_min).toBe(10)
        expect(merged.market_cap_max).toBe(500)
        expect(merged.markets).toEqual(['main'])
        expect(merged.board_symbols).toEqual(['600089.SH'])
    })

    it('replaces signal-dimension filters when switching deep after shallow', () => {
        const afterShallow = {
            date: '2026-12-08',
            weekly_gs_signal: 'G_zone',
            position_index_min: 10,
            position_index_max: 50,
            orbit_dist_min: -3,
            orbit_dist_max: 0,
        }
        const merged = mergeStrategyFilter(afterShallow, {
            key: 'deep',
            filters: {
                weekly_gs_signal: 'S_zone',
                gs_signal: 'S_zone',
                orbit_status: ['below2'],
                position_index_max: 10,
                radar_wave_max: 0.45,
            },
        })
        // 浅回踩残留字段必须被清除，否则 position_index==10 且 orbit_dist∈[-3,0] 叠加成空集
        expect(merged.position_index_min).toBeUndefined()
        expect(merged.orbit_dist_min).toBeUndefined()
        expect(merged.orbit_dist_max).toBeUndefined()
        // 深回踩自身字段生效
        expect(merged.weekly_gs_signal).toBe('S_zone')
        expect(merged.gs_signal).toBe('S_zone')
        expect(merged.orbit_status).toEqual(['below2'])
        expect(merged.position_index_max).toBe(10)
        expect(merged.radar_wave_max).toBe(0.45)
        expect(merged.strategy).toBe('deep')
    })

    it('carries strategy key through', () => {
        expect(mergeStrategyFilter({}, { key: 'a', filters: {} }).strategy).toBe('a')
    })
})
