import { useEffect, useState } from 'react'
import { Zap } from 'lucide-react'
import { api } from '@/services/api'
import type { ScreenerStrategy } from '@/types'

interface Props {
    active: string | undefined
    loading: boolean
    onSelect: (strategy: ScreenerStrategy) => void
}

export default function ScreenerStrategyButtons({ active, loading, onSelect }: Props) {
    const [strategies, setStrategies] = useState<ScreenerStrategy[]>([])

    useEffect(() => {
        api.screenerStrategies().then(setStrategies).catch(() => {})
    }, [])

    if (strategies.length === 0) return null

    return (
        <div className="space-y-2 pb-3 mb-3 border-b border-slate-200 dark:border-slate-700">
            <label className="text-xs font-medium text-slate-500 dark:text-slate-400">一键策略</label>
            <div className="grid grid-cols-2 gap-1.5">
                {strategies.map(s => (
                    <button key={s.key}
                        title={s.description}
                        disabled={loading}
                        onClick={() => onSelect(s)}
                        className={`text-left rounded-lg border px-2 py-1.5 text-xs leading-tight transition
                            ${active === s.key
                                ? 'border-blue-400 bg-blue-50 text-blue-700 dark:bg-blue-900 dark:text-blue-300'
                                : 'border-slate-200 dark:border-slate-700 text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-800'}`}>
                        <span className="flex items-center gap-1 font-medium">
                            <Zap className="w-3 h-3" />{s.name}
                        </span>
                    </button>
                ))}
            </div>
            <p className="text-[11px] text-slate-400">
                {strategies.find(s => s.key === active)?.description || '点按钮即按预设参数筛选'}
            </p>
        </div>
    )
}
