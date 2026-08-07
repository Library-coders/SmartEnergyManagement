import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { BarChart3, Bolt, DollarSign, ShieldCheck } from 'lucide-react'

const cards = [
	{
		key: 'totalCost',
		label: 'Total Cost',
		prefix: '$',
		icon: DollarSign,
	},
	{
		key: 'reliability',
		label: 'Reliability',
		suffix: '%',
		icon: ShieldCheck,
	},
	{
		key: 'generators',
		label: 'Active Generators',
		icon: Bolt,
	},
	{
		key: 'carbonScore',
		label: 'Carbon Score',
		icon: BarChart3,
	},
]

function AnimatedValue({ value, prefix = '', suffix = '' }) {
	const [displayValue, setDisplayValue] = useState(0)

	useEffect(() => {
		let animationFrameId = 0
		const duration = 900
		const startTime = performance.now()

		const tick = (now) => {
			const progress = Math.min((now - startTime) / duration, 1)
			const eased = 1 - (1 - progress) ** 3
			setDisplayValue(Math.round(value * eased))

			if (progress < 1) {
				animationFrameId = window.requestAnimationFrame(tick)
			}
		}

		animationFrameId = window.requestAnimationFrame(tick)

		return () => window.cancelAnimationFrame(animationFrameId)
	}, [value])

	return (
		<span>
			{prefix}
			{displayValue.toLocaleString()}
			{suffix}
		</span>
	)
}

export default function StatsCards({ stats, loading, error }) {
	const grid = useMemo(
		() =>
			cards.map((card) => ({
				...card,
				value: Number(stats?.[card.key] ?? 0),
			})),
		[stats],
	)

	return (
		<div className="stats-grid">
			{grid.map(({ key, label, value, prefix, suffix, icon: Icon }, index) => (
				<motion.article
					key={key}
					className="stats-card"
					initial={{ opacity: 0, y: 18 }}
					animate={{ opacity: 1, y: 0 }}
					transition={{ duration: 0.4, delay: index * 0.08 }}
				>
					<div className="stats-card-header">
						<div className="stats-icon-wrap">
							<Icon size={18} />
						</div>
						<p>{label}</p>
					</div>

					<div className="stats-value">
						{loading ? '—' : <AnimatedValue value={value} prefix={prefix} suffix={suffix} />}
					</div>

					{error ? <p className="stats-meta error">{error}</p> : <p className="stats-meta">Live data</p>}
				</motion.article>
			))}
		</div>
	)
}
