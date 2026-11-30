import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { LoaderCircle, Play } from 'lucide-react'
import {
	CartesianGrid,
	Line,
	LineChart,
	ResponsiveContainer,
	Tooltip,
	XAxis,
	YAxis,
} from 'recharts'

const GENERATOR_NAMES = ['Coal', 'Gas turbine 1', 'Gas turbine 2', 'Hydro', 'Diesel peaker']

const INITIAL_PARAMETERS = {
	ga: {
		population: 100,
		generations: 80,
		mutation_rate: 0.02,
	},
	aco: {
		n_ants: 30,
		evaporation: 0.3,
	},
	pso: {
		n_particles: 50,
		w: 0.7,
	},
}

const tooltipStyle = {
	background: 'var(--panel)',
	border: '1px solid var(--border)',
	borderRadius: '12px',
	color: 'var(--text)',
}

function RangeControl({ id, label, min, max, step = 1, value, formatValue, onChange }) {
	return (
		<div className="simulation-range">
			<div className="simulation-range-heading">
				<label htmlFor={id}>{label}</label>
				<output htmlFor={id}>{formatValue(value)}</output>
			</div>
			<input
				id={id}
				type="range"
				min={min}
				max={max}
				step={step}
				value={value}
				onChange={(event) => onChange(Number(event.target.value))}
			/>
			<div className="simulation-range-bounds" aria-hidden="true">
				<span>{min}</span>
				<span>{max}</span>
			</div>
		</div>
	)
}

function ProgressChart({ title, data, xKey, lines, secondaryAxis = false }) {
	return (
		<motion.section className="simulation-chart" aria-label={title}>
			<div className="simulation-chart-heading">
				<h2>{title}</h2>
				<span>{data.length ? `${data.length} updates` : 'Waiting for data'}</span>
			</div>
			<div className="simulation-chart-legend" aria-hidden="true">
				{lines.map((line) => (
					<span key={line.dataKey}>
						<i style={{ backgroundColor: line.color }} />
						{line.name}
					</span>
				))}
			</div>
			{data.length ? (
				<div className="simulation-chart-canvas">
					<ResponsiveContainer width="100%" height={240}>
						<LineChart data={data} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
							<CartesianGrid stroke="var(--border)" strokeDasharray="3 4" />
							<XAxis dataKey={xKey} tickLine={false} stroke="var(--muted)" minTickGap={24} />
							<YAxis yAxisId="left" tickLine={false} stroke="var(--muted)" width={48} />
							{secondaryAxis ? (
								<YAxis
									yAxisId="right"
									orientation="right"
									tickLine={false}
									stroke="var(--muted)"
									width={42}
								/>
							) : null}
							<Tooltip contentStyle={tooltipStyle} />
							{lines.map((line) => (
								<Line
									key={line.dataKey}
									type="monotone"
									dataKey={line.dataKey}
									name={line.name}
									yAxisId={line.yAxisId ?? 'left'}
									stroke={line.color}
									strokeWidth={2.2}
									dot={false}
									activeDot={{ r: 4, strokeWidth: 0 }}
									isAnimationActive={false}
									connectNulls
								/>
							))}
						</LineChart>
					</ResponsiveContainer>
				</div>
			) : (
				<div className="simulation-chart-empty">
					<span>Run a simulation to see live convergence.</span>
				</div>
			)}
		</motion.section>
	)
}

function ScheduleHeatmap({ schedule }) {
	return (
		<section className="simulation-schedule" aria-labelledby="schedule-title">
			<div className="simulation-section-heading">
				<div>
					<h2 id="schedule-title">Generator schedule</h2>
					<p>Hourly on/off plan from the completed optimization run.</p>
				</div>
				<div className="simulation-schedule-legend" aria-label="Schedule legend">
					<span><i className="schedule-swatch is-on" />Online</span>
					<span><i className="schedule-swatch" />Offline</span>
				</div>
			</div>

			{schedule ? (
				<div className="simulation-schedule-scroll">
					<table className="simulation-schedule-table">
						<caption className="sr-only">Generator availability by hour</caption>
						<thead>
							<tr>
								<th scope="col">Hour</th>
								{GENERATOR_NAMES.map((name) => <th key={name} scope="col">{name}</th>)}
							</tr>
						</thead>
						<tbody>
							{schedule.map((hourState, hour) => (
								<tr key={hour}>
									<th scope="row">{String(hour).padStart(2, '0')}:00</th>
									{GENERATOR_NAMES.map((name, generator) => {
										const online = Boolean(hourState?.[generator])
										return (
											<td key={name}>
												<span
													className={`schedule-cell ${online ? 'is-on' : ''}`}
													role="img"
													aria-label={`${name} ${online ? 'online' : 'offline'} at ${hour}:00`}
												/>
											</td>
										)
									})}
								</tr>
							))}
						</tbody>
					</table>
				</div>
			) : (
				<div className="simulation-schedule-empty">
					<span>Schedule appears here when the optimizer finishes.</span>
					<span>24 hours <b>×</b> 5 generators</span>
				</div>
			)}
		</section>
	)
}

export default function Simulation() {
	const [parameters, setParameters] = useState(INITIAL_PARAMETERS)
	const [isRunning, setIsRunning] = useState(false)
	const [streamStage, setStreamStage] = useState('')
	const [error, setError] = useState('')
	const [gaProgress, setGaProgress] = useState([])
	const [acoProgress, setAcoProgress] = useState([])
	const [psoProgress, setPsoProgress] = useState([])
	const [schedule, setSchedule] = useState(null)
	const eventSourceRef = useRef(null)
	const configRequestRef = useRef(null)

	useEffect(() => () => {
		configRequestRef.current?.abort()
		eventSourceRef.current?.close()
		eventSourceRef.current = null
	}, [])

	function updateParameter(algorithm, name, value) {
		setParameters((current) => ({
			...current,
			[algorithm]: {
				...current[algorithm],
				[name]: value,
			},
		}))
	}

	async function runSimulation() {
		setIsRunning(true)
		setStreamStage('Saving settings')
		setError('')
		setGaProgress([])
		setAcoProgress([])
		setPsoProgress([])
		setSchedule(null)
		eventSourceRef.current?.close()
		eventSourceRef.current = null

		const controller = new AbortController()
		configRequestRef.current = controller

		try {
			const response = await fetch('http://localhost:8000/api/optimize/config', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify(parameters),
				signal: controller.signal,
			})

			if (!response.ok) {
				throw new Error(`Could not save simulation settings (${response.status}).`)
			}

			const result = await response.json()
			if (result.status !== 'stored') {
				throw new Error('The server did not confirm the simulation settings.')
			}

			if (controller.signal.aborted) {
				return
			}

			setStreamStage('Connecting to optimizer')
			const eventSource = new EventSource('http://localhost:8000/stream/optimize')
			eventSourceRef.current = eventSource

			eventSource.onmessage = (event) => {
				if (eventSourceRef.current !== eventSource) {
					return
				}

				let payload
				try {
					payload = JSON.parse(event.data)
				} catch {
					eventSource.close()
					eventSourceRef.current = null
					setIsRunning(false)
					setStreamStage('Stream error')
					setError('The optimizer sent an unreadable progress update.')
					return
				}

				if (payload.stage === 'ga') {
					setStreamStage('Genetic algorithm')
					setGaProgress((current) => [
						...current,
						{
							generation: payload.generation,
							best_cost: payload.best_cost,
							avg_cost: payload.avg_cost,
						},
					])
				} else if (payload.stage === 'aco') {
					setStreamStage('Ant colony optimization')
					const pheromones = payload.pheromone_matrix?.flat(2) ?? []
					const pheromoneMean = pheromones.length
						? pheromones.reduce((sum, value) => sum + Number(value), 0) / pheromones.length
						: null
					setAcoProgress((current) => [
						...current,
						{
							iteration: payload.iteration,
							best_routing_cost: payload.best_routing_cost,
							pheromone_mean: pheromoneMean,
						},
					])
				} else if (payload.stage === 'pso') {
					setStreamStage('Particle swarm optimization')
					setPsoProgress((current) => [
						...current,
						{
							iteration: payload.iteration,
							best_cost: payload.best_cost,
							avg_cost: payload.avg_cost,
						},
					])
				} else if (payload.stage === 'complete') {
					const finalSchedule = payload.best_chromosome
					if (
						Array.isArray(finalSchedule) &&
						finalSchedule.length === 24 &&
						finalSchedule.every((hour) => Array.isArray(hour) && hour.length === GENERATOR_NAMES.length)
					) {
						setSchedule(finalSchedule)
					} else {
						setError('The optimizer finished without a valid 24-hour generator schedule.')
					}
					eventSource.close()
					eventSourceRef.current = null
					setIsRunning(false)
					setStreamStage('Complete')
				}
			}

			eventSource.onerror = () => {
				if (eventSourceRef.current !== eventSource) {
					return
				}

				eventSource.close()
				eventSourceRef.current = null
				setIsRunning(false)
				setStreamStage('Stream interrupted')
				setError('The progress stream was interrupted. Run the simulation again.')
			}
		} catch (requestError) {
			if (requestError.name !== 'AbortError') {
				setIsRunning(false)
				setStreamStage('Unable to start')
				setError(requestError.message || 'Could not start the simulation.')
			}
		} finally {
			if (configRequestRef.current === controller) {
				configRequestRef.current = null
			}
		}
	}

	return (
		<motion.div
			className="simulation-page"
			initial={{ y: 8 }}
			animate={{ y: 0 }}
			transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
		>
			<header className="simulation-header">
				<div>
					<h1>Simulation</h1>
					<p>Adjust the search parameters, then follow each optimizer as it converges on a 24-hour schedule.</p>
				</div>
				<div className="simulation-header-actions">
					<div className={`simulation-state ${isRunning ? 'is-running' : ''}`} role="status">
						<i />
						<span>{isRunning ? streamStage : streamStage || 'Ready to run'}</span>
					</div>
					<button type="button" className="primary-button" onClick={runSimulation} disabled={isRunning}>
						{isRunning ? <LoaderCircle className="spin" size={18} /> : <Play size={18} />}
						<span>{isRunning ? 'Simulation running' : 'Run Simulation'}</span>
					</button>
				</div>
			</header>

			{error ? <div className="simulation-error" role="alert">{error}</div> : null}

			<section className="simulation-controls" aria-labelledby="parameter-title">
				<div className="simulation-section-heading">
					<div>
						<h2 id="parameter-title">Optimization parameters</h2>
						<p>Settings are sent to the backend before the live stream starts.</p>
					</div>
				</div>
				<div className="simulation-parameter-groups">
					<fieldset className="simulation-parameter-group">
						<legend>Genetic algorithm <span>GA</span></legend>
						<RangeControl
							id="ga-population"
							label="Population size"
							min={10}
							max={100}
							value={parameters.ga.population}
							formatValue={(value) => value}
							onChange={(value) => updateParameter('ga', 'population', value)}
						/>
						<RangeControl
							id="ga-generations"
							label="Generations"
							min={10}
							max={200}
							value={parameters.ga.generations}
							formatValue={(value) => value}
							onChange={(value) => updateParameter('ga', 'generations', value)}
						/>
						<RangeControl
							id="ga-mutation"
							label="Mutation rate"
							min={0.01}
							max={0.5}
							step={0.01}
							value={parameters.ga.mutation_rate}
							formatValue={(value) => Number(value).toFixed(2)}
							onChange={(value) => updateParameter('ga', 'mutation_rate', value)}
						/>
					</fieldset>

					<fieldset className="simulation-parameter-group">
						<legend>Ant colony optimization <span>ACO</span></legend>
						<RangeControl
							id="aco-ants"
							label="Number of ants"
							min={5}
							max={50}
							value={parameters.aco.n_ants}
							formatValue={(value) => value}
							onChange={(value) => updateParameter('aco', 'n_ants', value)}
						/>
						<RangeControl
							id="aco-evaporation"
							label="Evaporation rate"
							min={0.1}
							max={0.9}
							step={0.1}
							value={parameters.aco.evaporation}
							formatValue={(value) => Number(value).toFixed(1)}
							onChange={(value) => updateParameter('aco', 'evaporation', value)}
						/>
					</fieldset>

					<fieldset className="simulation-parameter-group">
						<legend>Particle swarm optimization <span>PSO</span></legend>
						<RangeControl
							id="pso-swarm"
							label="Swarm size"
							min={5}
							max={50}
							value={parameters.pso.n_particles}
							formatValue={(value) => value}
							onChange={(value) => updateParameter('pso', 'n_particles', value)}
						/>
						<RangeControl
							id="pso-inertia"
							label="Inertia weight"
							min={0.1}
							max={1}
							step={0.1}
							value={parameters.pso.w}
							formatValue={(value) => Number(value).toFixed(1)}
							onChange={(value) => updateParameter('pso', 'w', value)}
						/>
					</fieldset>
				</div>
			</section>

			<section className="simulation-results" aria-label="Live optimizer progress">
				<ProgressChart
					title="GA fitness"
					data={gaProgress}
					xKey="generation"
					lines={[
						{ dataKey: 'best_cost', name: 'Best fitness', color: 'var(--accent)' },
						{ dataKey: 'avg_cost', name: 'Population average', color: '#34d399' },
					]}
				/>
				<ProgressChart
					title="ACO pheromone & cost"
					data={acoProgress}
					xKey="iteration"
					secondaryAxis
					lines={[
						{ dataKey: 'best_routing_cost', name: 'Best routing cost', color: 'var(--accent)' },
						{ dataKey: 'pheromone_mean', name: 'Mean pheromone', color: '#fbbf24', yAxisId: 'right' },
					]}
				/>
				<ProgressChart
					title="PSO particle best"
					data={psoProgress}
					xKey="iteration"
					lines={[
						{ dataKey: 'best_cost', name: 'Global best cost', color: 'var(--accent)' },
						{ dataKey: 'avg_cost', name: 'Particle average', color: '#c084fc' },
					]}
				/>
			</section>

			<ScheduleHeatmap schedule={schedule} />
		</motion.div>
	)
}
