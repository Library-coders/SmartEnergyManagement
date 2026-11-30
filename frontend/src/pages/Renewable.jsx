import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { AlertCircle, LoaderCircle, Sun, Wind, Zap } from 'lucide-react'
import {
	Area,
	AreaChart,
	CartesianGrid,
	Line,
	ResponsiveContainer,
	Tooltip,
	XAxis,
	YAxis,
} from 'recharts'

const LOW_AVAILABILITY_MWH = 0.1

const tooltipStyle = {
	background: 'var(--panel)',
	border: '1px solid var(--border)',
	borderRadius: '12px',
	color: 'var(--text)',
}

function validateForecast(payload) {
	const fields = ['hours', 'solar_mw', 'wind_mw', 'total_renewable_mw']
	const isValid = fields.every((field) => Array.isArray(payload?.[field]) && payload[field].length === 24)

	if (!isValid) {
		throw new Error('The renewable forecast did not contain 24 hourly readings.')
	}

	for (const field of fields.slice(1)) {
		if (!payload[field].every((value) => Number.isFinite(Number(value)))) {
			throw new Error('The renewable forecast contains invalid power readings.')
		}
	}

	return {
		hours: payload.hours,
		solar_mw: payload.solar_mw.map(Number),
		wind_mw: payload.wind_mw.map(Number),
		total_renewable_mw: payload.total_renewable_mw.map(Number),
	}
}

function RenewableStat({ label, value, unit, icon: Icon, className = '' }) {
	return (
		<article className={`stats-card renewable-stat-card ${className}`}>
			<div className="stats-card-header">
				<div className="stats-icon-wrap">
					<Icon size={18} />
				</div>
				<p>{label}</p>
			</div>
			<div className="stats-value">
				{value.toFixed(2)}
				<small>{unit}</small>
			</div>
			<p className="stats-meta">Next 24 hours</p>
		</article>
	)
}

export default function Renewable() {
	const [forecast, setForecast] = useState(null)
	const [loading, setLoading] = useState(true)
	const [error, setError] = useState('')
	const [retryCount, setRetryCount] = useState(0)

	useEffect(() => {
		const controller = new AbortController()

		async function loadForecast() {
			setLoading(true)
			setError('')

			try {
				const response = await fetch('http://localhost:8000/api/renewable', {
					signal: controller.signal,
				})

				if (!response.ok) {
					throw new Error(`Forecast request failed (${response.status}).`)
				}

				const payload = validateForecast(await response.json())
				setForecast(payload)
			} catch (requestError) {
				if (!controller.signal.aborted) {
					setError(requestError.message || 'Unable to load renewable forecast.')
				}
			} finally {
				if (!controller.signal.aborted) {
					setLoading(false)
				}
			}
		}

		loadForecast()
		return () => controller.abort()
	}, [retryCount])

	const chartData = useMemo(
		() =>
			forecast?.hours.map((hour, index) => ({
				hour: String(hour).slice(-5),
				solar_mw: forecast.solar_mw[index],
				wind_mw: forecast.wind_mw[index],
				total_renewable_mw: forecast.total_renewable_mw[index],
			})) ?? [],
		[forecast],
	)

	const stats = useMemo(() => {
		if (!forecast) {
			return null
		}

		return {
			peakSolar: Math.max(...forecast.solar_mw),
			peakWind: Math.max(...forecast.wind_mw),
			dailyTotal: forecast.total_renewable_mw.reduce((total, value) => total + value, 0),
		}
	}, [forecast])

	return (
		<motion.div
			className="renewable-page"
			initial={{ opacity: 0, y: 8 }}
			animate={{ opacity: 1, y: 0 }}
			transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
		>
			<header className="simulation-header renewable-header">
				<div>
					<h1>Renewable energy</h1>
					<p>Hourly solar and wind generation forecast for Ranchi.</p>
				</div>
				<div className="renewable-period">Next 24 hours <span>·</span> MW</div>
			</header>

			{stats ? (
				<section className="renewable-stats-grid" aria-label="Renewable forecast summary">
					<RenewableStat label="Peak Solar" value={stats.peakSolar} unit="MW" icon={Sun} />
					<RenewableStat label="Peak Wind" value={stats.peakWind} unit="MW" icon={Wind} />
					<RenewableStat label="Total Daily Renewable" value={stats.dailyTotal} unit="MWh" icon={Zap} />
				</section>
			) : null}

			{stats && stats.dailyTotal < LOW_AVAILABILITY_MWH ? (
				<div className="renewable-low" role="status">
					<AlertCircle size={18} />
					<span>Low renewable availability today</span>
				</div>
			) : null}

			<section className="simulation-chart renewable-chart" aria-labelledby="renewable-chart-title">
				<div className="simulation-chart-heading renewable-chart-heading">
					<h2 id="renewable-chart-title">Generation forecast</h2>
					<span>Hourly output</span>
				</div>

				<div className="simulation-chart-legend" aria-label="Chart series">
					<span><i className="renewable-legend-solar" />Solar</span>
					<span><i className="renewable-legend-wind" />Wind</span>
					<span><i className="renewable-legend-total" />Total renewable</span>
				</div>

				{loading ? (
					<div className="renewable-state" role="status">
						<LoaderCircle className="spin" size={20} />
						<span>Loading renewable forecast...</span>
					</div>
				) : error ? (
					<div className="renewable-state renewable-error-state" role="alert">
						<AlertCircle size={20} />
						<p>{error}</p>
						<button type="button" className="renewable-retry" onClick={() => setRetryCount((count) => count + 1)}>
							Try again
						</button>
					</div>
				) : (
					<div className="renewable-chart-canvas">
						<ResponsiveContainer width="100%" height="100%">
							<AreaChart data={chartData} margin={{ top: 12, right: 12, left: -18, bottom: 0 }}>
								<CartesianGrid stroke="var(--border)" strokeDasharray="3 4" />
								<XAxis
									dataKey="hour"
									tickLine={false}
									stroke="var(--muted)"
									minTickGap={24}
									interval={3}
								/>
								<YAxis
									tickLine={false}
									stroke="var(--muted)"
									width={50}
									tickFormatter={(value) => Number(value).toFixed(2)}
								/>
								<Tooltip
									contentStyle={tooltipStyle}
									labelStyle={{ color: 'var(--muted)' }}
									formatter={(value, name) => [`${Number(value).toFixed(3)} MW`, name]}
								/>
								<Area
									type="monotone"
									dataKey="solar_mw"
									name="Solar"
									stackId="renewable"
									stroke="var(--accent)"
									fill="var(--accent)"
									fillOpacity={0.28}
									isAnimationActive={false}
								/>
								<Area
									type="monotone"
									dataKey="wind_mw"
									name="Wind"
									stackId="renewable"
									stroke="#34d399"
									fill="#34d399"
									fillOpacity={0.24}
									isAnimationActive={false}
								/>
								<Line
									type="monotone"
									dataKey="total_renewable_mw"
									name="Total renewable"
									stroke="#fbbf24"
									strokeWidth={2.5}
									dot={false}
									activeDot={{ r: 4, strokeWidth: 0 }}
									isAnimationActive={false}
								/>
							</AreaChart>
						</ResponsiveContainer>
					</div>
				)}
			</section>
		</motion.div>
	)
}
