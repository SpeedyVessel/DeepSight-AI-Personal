import { AnalyzeOptions, AnalyzeRouteOptions, AnalyzeRouteResponse, PollResponse, SidebarResponse } from './API';

let initialized = false;

export default function Initialize() {
    if(initialized) return;
    initialized = true;

    // Use mock components in development mode
    if(!__CONTAINER__) {
        const ERROR_CHANCE = 0.10;
        class MockEndpoint implements IEndpoint {
            public analyze(options: AnalyzeOptions, init?: any): Promise<PollResponse> {
                return new Promise((resolve, reject) => {
                    setTimeout(() => {
                        if(Math.random() <= ERROR_CHANCE) return reject("Mock API rejection")
                        resolve({
                            grid: options.grid,
                            job_id: "mock_job_id",
                            status: "DONE",
                            summary: `Mock response for query: "${options.query}" on grid: "${options.grid}"`,
                            updated_at: Date.now(),
                        });
                    }, 5000);
                })
            }

            public analyzeRoute(options: AnalyzeRouteOptions, init?: any): Promise<AnalyzeRouteResponse> {
                return new Promise((resolve, reject) => {
                    setTimeout(() => {
                        if(Math.random() <= ERROR_CHANCE) return reject("Mock API rejection")
                        resolve({
                            summary: `Mock response for route analysis: ${options.route_id}`,
                            route_id: options.route_id
                        });
                    }, 5000);
                })
            }

            public getGridSections(grid: string): Promise<SidebarResponse> {
                return new Promise((resolve, reject) => {
                    setTimeout(() => {
                        if(Math.random() <= ERROR_CHANCE) return reject("Mock API rejection")
                        resolve({
                            weather: {
                                data: {
                                    apparent_temperature: 42,
                                    temperature_2m: 43,
                                    visibility: 7,
                                    wind_gusts_10m: 12,
                                    wind_speed_10m: 45
                                }
                            }
                        });
                    }, 5000);
                });
            }
        }

        globalThis.Endpoint ??= new MockEndpoint();
    }
    else if(__CONTAINER__) {
        const API_BASE = '/api';
        class Endpoint implements IEndpoint {
            public async analyze({grid, query, marker_name}: AnalyzeOptions, init: any = {}): Promise<PollResponse> {
                // 0. Preprocess query with marker_name if provided
                if(marker_name) {
                    query = `NOTE: Refer to the coordinates "${grid}" as "${marker_name}" in your response.\n${query}`;
                }

                try {
                    // 1. Submit the request
                    const submitRes = await fetch(`${API_BASE}/analyze`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ grid, query }),
                        ...init,
                    })

                    if (!submitRes.ok) {
                        let msg = `Request failed: ${submitRes.status}`
                        try {
                            const j = await submitRes.json()
                            if (j?.detail) msg = j.detail
                        } catch {}
                        throw new Error(msg)
                    }

                    const o = await submitRes.json() // returns { job_id: string, status: 'QUEUED' }
                    const job_id = o.job_id

                    // 2. Poll for result
                    const maxAttempts = 2400 // 60 seconds at 500ms intervals
                    let attempts = 0

                    while (attempts < maxAttempts) {
                        await new Promise(resolve => setTimeout(resolve, 500))

                        try {
                            const pollRes = await fetch(`${API_BASE}/results/${job_id}`)

                            if (pollRes.ok) {
                                const result = await pollRes.json()
                                return {
                                    summary: result.summary,
                                    sections: result.sections,
                                    grid: grid,
                                    job_id: result.job_id,
                                    status: result.status,
                                    updated_at: result.updated_at
                                }
                            }

                        if (pollRes.status === 404) {
                            // Result not ready yet, keep polling
                            attempts++
                            continue
                        }

                        // Some other error
                        throw new Error(`Poll failed: ${pollRes.status}`)

                        } catch (pollError) {
                            console.warn(`Poll attempt ${attempts + 1} failed:`, pollError)
                            attempts++
                        }
                    }

                    throw new Error(`Request timeout - no response after ${maxAttempts} attempts!`)
                } 
                catch (error) {
                    console.error('Analyze error:', error)
                    throw error
                }
            }

            public async analyzeRoute(options: AnalyzeRouteOptions, init?: any): Promise<AnalyzeRouteResponse> {
                const route = AppState.Navigation.getState().routes.find(r => r.routeId === options.route_id);
                if(!route) throw new Error(`Route with id ${options.route_id} not found`);
                const markers = AppState.MapData.getMarkersByRouteId(options.route_id);
                if(!markers || markers.length === 0) throw new Error(`No markers found for ids ${options.marker_ids.join(', ')}`);
                let count = 0;
                let summary = `# Analysis of Route: ${route.routeName}`
                options.on_update?.(count, options.marker_ids.length);
                for(const marker of markers) {
                    const result = await this.analyze({grid: marker.mgrs, query: "Provide weather and piracy data for this location, if available. If no data is available, return an empty string. The top level header should start with '##'. ", marker_name: marker.name}, init);
                    console.log(`Analysis for marker ${marker.name} (${marker.id}):`, result);
                    summary += "\n---\n" + result.summary;
                    options.on_update?.(++count, options.marker_ids.length);
                }
                return { summary, route_id: options.route_id };
            }

            public async getGridSections(grid: string): Promise<SidebarResponse> {
                try {
                    const res = await fetch(`${API_BASE}/grid/${grid}/sections`)
                    if (!res.ok) {
                      throw new Error(`Sidebar request failed: ${res.status}`)
                    }
                    return await res.json()
                    } catch (error) {
                    console.error('Sidebar API error:', error)
                    return {}  // Return empty object on error
                }
            }
        }

        globalThis.Endpoint ??= new Endpoint();
    }
}