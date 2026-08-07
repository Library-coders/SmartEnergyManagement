import { useCallback, useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import { AlertCircle, LoaderCircle, Play } from 'lucide-react'

import DemandCurve from '../components/DemandCurve.jsx'
import StatsCards from '../components/StatsCards.jsx'
import WeatherWidget from '../components/WeatherWidget.jsx'

const fallbackStats = {
	totalCost: 86466,
	reliability: 100,
	generators: 4,
	carbonScore: 72,
}

function ZoneStatusCard({ zoneData, loading, error }) {
	const rows = useMemo(
		() => [
			{ label: 'Residential', value: zoneData?.residential ?? 0 },
			{ label: 'Industrial', value: zoneData?.industrial ?? 0 },
			{ label: 'Hospital', value: zoneData?.hospital ?? 0 },
		],
		[zoneData],
	)

	return (
		<motion.section
			className="dashboard-panel zone-panel"
			initial={{ opacity: 0, y: 18 }}
			animate={{ opacity: 1, y: 0 }}
			transition={{ duration: 0.35, delay: 0.18 }}
		>
			<div className="panel-heading">
				<div>
					<p className="panel-kicker">Zones</p>
					<h2>Current Demand</h2>
				</div>
				<span className="panel-badge">MW</span>
			</div>

			{loading ? (
				<p className="panel-muted">Loading zone demand...</p>
			) : error ? (
				<p className="panel-error">{error}</p>
			) : (
				<div className="zone-list">
					{rows.map((row) => (
						<div key={row.label} className="zone-row">
							<span>{row.label}</span>
							<strong>{Number(row.value).toFixed(1)}</strong>
						</div>
					))}
				</div>
			)}
		</motion.section>
	)
}

export default function Dashboard() {
	const [stats, setStats] = useState(fallbackStats)
	const [statsLoading, setStatsLoading] = useState(true)
	const [statsError, setStatsError] = useState('')
	const [optimizeLoading, setOptimizeLoading] = useState(false)
	const [zoneData, setZoneData] = useState(null)
	const [zoneLoading, setZoneLoading] = useState(true)
	const [zoneError, setZoneError] = useState('')

	const loadStats = useCallback(async () => {
		setStatsLoading(true)
		setStatsError('')

		try {
			const response = await fetch('http://localhost:8000/api/stats')

			if (response.status === 404) {
				setStats(fallbackStats)
				return
			}

			if (!response.ok) {
				throw new Error(`Stats request failed (${response.status})`) 
			}

			const payload = await response.json()
			setStats({
				totalCost: Number(payload.totalCost ?? payload.total_cost ?? fallbackStats.totalCost),
				reliability: Number(payload.reliability ?? payload.reliability_pct ?? fallbackStats.reliability),
				generators: Number(payload.generators ?? payload.activeGenerators ?? fallbackStats.generators),
				carbonScore: Number(payload.carbonScore ?? payload.carbon_score ?? fallbackStats.carbonScore),
			})
		} catch (fetchError) {
			setStats(fallbackStats)
			setStatsError('Unable to load live stats.')
		} finally {
			setStatsLoading(false)
		}
	}, [])

	const loadDemandZones = useCallback(async () => {
		setZoneLoading(true)
		setZoneError('')

		try {
			const response = await fetch('http://localhost:8000/api/demand')

			if (!response.ok) {
				throw new Error(`Demand request failed (${response.status})`)
			}

			const payload = await response.json()
			const currentHour = Number(
				new Intl.DateTimeFormat('en-GB', {
					timeZone: 'Asia/Kolkata',
					hour: 'numeric',
					hour12: false,
				}).format(new Date()),
			)

			setZoneData({
				residential: payload.residential?.[currentHour] ?? 0,
				industrial: payload.industrial?.[currentHour] ?? 0,
				hospital: payload.hospital?.[currentHour] ?? 0,
			})
		} catch (fetchError) {
			setZoneData({ residential: 0, industrial: 0, hospital: 0 })
			setZoneError('Unable to load zone demand.')
		} finally {
			setZoneLoading(false)
		}
	}, [])

	useEffect(() => {
		loadStats()
		loadDemandZones()
	}, [loadDemandZones, loadStats])

	const handleOptimize = useCallback(async () => {
		setOptimizeLoading(true)

		try {
			const response = await fetch('http://localhost:8000/api/optimize', {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json',
				},
				body: JSON.stringify({}),
			})

			if (!response.ok) {
				throw new Error(`Optimize request failed (${response.status})`)
			}

			await response.json()
			await Promise.all([loadStats(), loadDemandZones()])
		} catch (fetchError) {
			setStatsError('Optimization failed to start.')
		} finally {
			setOptimizeLoading(false)
		}
	}, [loadDemandZones, loadStats])

	return (
		<div className="dashboard-page">
			<motion.section
				className="hero-panel"
				initial={{ opacity: 0, y: 12 }}
				animate={{ opacity: 1, y: 0 }}
				transition={{ duration: 0.3 }}
			>
				<div>
					<p className="panel-kicker">Operations Overview</p>
					<h1>Dashboard</h1>
					<p className="hero-copy">Monitor costs, reliability, weather, and load distribution in real time.</p>
				</div>

				<button type="button" className="primary-button" onClick={handleOptimize} disabled={optimizeLoading}>
					{optimizeLoading ? <LoaderCircle className="spin" size={18} /> : <Play size={18} />}
					<span>{optimizeLoading ? 'Optimizing...' : 'Run Optimization'}</span>
				</button>
			</motion.section>

			<StatsCards stats={stats} loading={statsLoading} error={statsError} />

			{statsError ? (
				<div className="inline-warning">
					<AlertCircle size={16} />
					<span>{statsError}</span>
				</div>
			) : null}

			<DemandCurve />

			<div className="bottom-grid">
				<WeatherWidget />
				<ZoneStatusCard zoneData={zoneData} loading={zoneLoading} error={zoneError} />
			</div>
		</div>
	)
}
