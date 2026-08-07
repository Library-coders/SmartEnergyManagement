import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import { Cloud, Sun, Wind, Zap } from 'lucide-react'

const weatherUrl =
	'https://api.open-meteo.com/v1/forecast?latitude=23.73&longitude=85.31&current=temperature_2m,wind_speed_10m,cloud_cover&daily=solar_radiation_sum&timezone=Asia%2FKolkata&forecast_days=1'

function Metric({ icon: Icon, label, value }) {
	return (
		<div className="weather-metric">
			<Icon size={18} />
			<div>
				<p>{label}</p>
				<strong>{value}</strong>
			</div>
		</div>
	)
}

export default function WeatherWidget() {
	const [data, setData] = useState(null)
	const [loading, setLoading] = useState(true)
	const [error, setError] = useState('')

	useEffect(() => {
		const controller = new AbortController()

		async function loadWeather() {
			setLoading(true)
			setError('')

			try {
				const response = await fetch(weatherUrl, { signal: controller.signal })

				if (!response.ok) {
					throw new Error(`Weather request failed (${response.status})`)
				}

				const payload = await response.json()
				setData(payload)
			} catch (fetchError) {
				if (fetchError.name !== 'AbortError') {
					setError('Unable to load weather data.')
				}
			} finally {
				setLoading(false)
			}
		}

		loadWeather()

		return () => controller.abort()
	}, [])

	const current = data?.current ?? {}
	const daily = data?.daily ?? {}

	return (
		<motion.section
			className="dashboard-panel weather-panel"
			initial={{ opacity: 0, y: 18 }}
			animate={{ opacity: 1, y: 0 }}
			transition={{ duration: 0.35 }}
		>
			<div className="panel-heading">
				<div>
					<p className="panel-kicker">Weather</p>
					<h2>Live Conditions</h2>
				</div>
				<Sun size={18} className="accent-icon" />
			</div>

			{loading ? (
				<p className="panel-muted">Loading weather...</p>
			) : error ? (
				<p className="panel-error">{error}</p>
			) : (
				<div className="weather-content">
					<Metric icon={Sun} label="Temperature" value={`${Math.round(current.temperature_2m ?? 0)}°C`} />
					<Metric icon={Wind} label="Wind Speed" value={`${Math.round(current.wind_speed_10m ?? 0)} km/h`} />
					<Metric icon={Cloud} label="Cloud Cover" value={`${Math.round(current.cloud_cover ?? 0)}%`} />
					<Metric icon={Zap} label="Solar Irradiance" value={`${Math.round(daily.solar_radiation_sum?.[0] ?? 0)} W/m²`} />
				</div>
			)}
		</motion.section>
	)
}
