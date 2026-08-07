import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import {
	Area,
	CartesianGrid,
	AreaChart,
	ResponsiveContainer,
	Tooltip,
	XAxis,
	YAxis,
} from 'recharts'

const colorMap = {
	residential: '#38bdf8',
	industrial: '#22c55e',
	hospital: '#f59e0b',
}

function normalizeDemand(payload) {
	const rows = []
	const sources = [
		['residential', payload?.residential],
		['industrial', payload?.industrial],
		['hospital', payload?.hospital],
	]

	for (let hour = 0; hour < 24; hour += 1) {
		const row = { hour }

		for (const [name, series] of sources) {
			row[name] = Number(Array.isArray(series) ? series[hour] ?? 0 : 0)
		}

		row.total = row.residential + row.industrial + row.hospital
		rows.push(row)
	}

	return rows
}

export default function DemandCurve() {
	const [payload, setPayload] = useState(null)
	const [loading, setLoading] = useState(true)
	const [error, setError] = useState('')

	useEffect(() => {
		const controller = new AbortController()

		async function loadDemand() {
			setLoading(true)
			setError('')

			try {
				const response = await fetch('http://localhost:8000/api/demand', {
					signal: controller.signal,
				})

				if (!response.ok) {
					throw new Error(`Demand request failed (${response.status})`)
				}

				setPayload(await response.json())
			} catch (fetchError) {
				if (fetchError.name !== 'AbortError') {
					setError('Unable to load demand curve.')
				}
			} finally {
				setLoading(false)
			}
		}

		loadDemand()

		return () => controller.abort()
	}, [])

	const data = useMemo(() => normalizeDemand(payload), [payload])

	return (
		<motion.section
			className="dashboard-panel demand-panel"
			initial={{ opacity: 0, y: 18 }}
			animate={{ opacity: 1, y: 0 }}
			transition={{ duration: 0.35, delay: 0.08 }}
		>
			<div className="panel-heading">
				<div>
					<p className="panel-kicker">Demand</p>
					<h2>24-Hour Duck Curve</h2>
				</div>
				<span className="panel-badge">MW</span>
			</div>

			{loading ? (
				<p className="panel-muted">Loading demand data...</p>
			) : error ? (
				<p className="panel-error">{error}</p>
			) : (
				<div className="chart-wrap">
					<ResponsiveContainer width="100%" height={360}>
						<AreaChart data={data}>
							<defs>
								<linearGradient id="residentialFill" x1="0" x2="0" y1="0" y2="1">
									<stop offset="5%" stopColor={colorMap.residential} stopOpacity={0.42} />
									<stop offset="95%" stopColor={colorMap.residential} stopOpacity={0.04} />
								</linearGradient>
								<linearGradient id="industrialFill" x1="0" x2="0" y1="0" y2="1">
									<stop offset="5%" stopColor={colorMap.industrial} stopOpacity={0.42} />
									<stop offset="95%" stopColor={colorMap.industrial} stopOpacity={0.04} />
								</linearGradient>
								<linearGradient id="hospitalFill" x1="0" x2="0" y1="0" y2="1">
									<stop offset="5%" stopColor={colorMap.hospital} stopOpacity={0.42} />
									<stop offset="95%" stopColor={colorMap.hospital} stopOpacity={0.04} />
								</linearGradient>
							</defs>
							<CartesianGrid stroke="var(--border)" strokeDasharray="3 4" />
							<XAxis
								dataKey="hour"
								tickFormatter={(hour) => String(hour)}
								stroke="var(--muted)"
							/>
							<YAxis stroke="var(--muted)" />
							<Tooltip
								contentStyle={{
									background: 'var(--panel)',
									border: '1px solid var(--border)',
									borderRadius: '14px',
									color: 'var(--text)',
								}}
							/>
							<Area
								type="monotone"
								dataKey="residential"
								stroke={colorMap.residential}
								fill="url(#residentialFill)"
								strokeWidth={2.2}
							/>
							<Area
								type="monotone"
								dataKey="industrial"
								stroke={colorMap.industrial}
								fill="url(#industrialFill)"
								strokeWidth={2.2}
							/>
							<Area
								type="monotone"
								dataKey="hospital"
								stroke={colorMap.hospital}
								fill="url(#hospitalFill)"
								strokeWidth={2.2}
							/>
						</AreaChart>
					</ResponsiveContainer>
				</div>
			)}
		</motion.section>
	)
}
