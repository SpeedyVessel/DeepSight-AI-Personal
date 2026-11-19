import { AnalyzeOptions, AnalyzeRouteOptions, AnalyzeRouteResponse, PollResponse, GridSections } from './API';
import * as mgrs from 'mgrs';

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
                            grid: options.grid || "", // Fallback added here
                            job_id: "mock_job_id",
                            status: "DONE",
                            summary: `Mock response for query: "${options.query}" on grid: "${options.grid}"`,
                            updated_at: Date.now(),
                        });
                    }, 5000);
                })
            }
            public getPiracyIncidents(): Promise<any[]> {
                return Promise.resolve([]);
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

            public getGridSections(grid: string): Promise<GridSections> {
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
                if(marker_name && grid) {
                    query = `NOTE: Refer to the coordinates "${grid}" as "${marker_name}" in your response.\n${query}`;
                }

                try {
                    // 1. Submit the request (safely handle missing grid)
                    const submitRes = await fetch(`${API_BASE}/analyze`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ grid: grid || "", query }),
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

                    const o = await submitRes.json() 
                    const job_id = o.job_id

                    // 2. Open SSE stream and wait for result
                    console.log(`[SSE] Opening stream for job_id=${job_id}`)
                    return new Promise<PollResponse>((resolve, reject) => {
                        const es = new EventSource(`${API_BASE}/results/${job_id}/stream`)

                        const clientTimeout = setTimeout(() => {
                            console.warn(`[SSE] Client-side timeout for job_id=${job_id}`)
                            es.close()
                            reject(new Error('Request timeout'))
                        }, 120000)

                        es.onmessage = (e) => {
                            console.log(`[SSE] Result received for job_id=${job_id}`)
                            clearTimeout(clientTimeout)
                            es.close()
                            const result = JSON.parse(e.data)
                            if (result.sections?.incidents) {
                                AppState.MapData.setIncidents(result.sections.incidents);
                            }
                            resolve({
                                summary: result.summary,
                                sections: result.sections,
                                grid: grid || "", 
                                job_id: result.job_id,
                                status: result.status,
                                updated_at: result.updated_at,
                            })
                        }

                        es.addEventListener('timeout', () => {
                            clearTimeout(clientTimeout)
                            es.close()
                            reject(new Error('Server timeout waiting for result'))
                        })

                        es.onerror = () => {
                            clearTimeout(clientTimeout)
                            es.close()
                            reject(new Error('SSE connection failed'))
                        }
                    })
                } 
                catch (error) {
                    console.error('Analyze error:', error)
                    throw error
                }
            }

            public async analyzeRoute(options: AnalyzeRouteOptions, init?: any): Promise<AnalyzeRouteResponse> {
                // 1. Gather route and marker data
                const route = AppState.Navigation.getState().routes.find(r => r.routeId === options.route_id);
                if(!route) throw new Error(`Route with id ${options.route_id} not found`);
                const markers = AppState.MapData.getMarkersByRouteId(options.route_id);
                if(!markers || markers.length === 0) throw new Error(`No markers found for ids ${options.marker_ids.join(', ')}`);
                
                // --- QUANTITATIVE MEASUREMENT: Start Timer ---
                console.time(`RouteAnalysis-${options.route_id}`);

                try {
                    const routeCoordinates = markers.map(m => {
                        const [lon, lat] = mgrs.toPoint(m.mgrs);
                        return [lon, lat];
                    });
                    
                    const exactIncidents = await this.getPiracyIncidentsInGeofence(routeCoordinates);
                    
                    if (exactIncidents && exactIncidents.length > 0) {
                        const mappedIncidents = exactIncidents.map(inc => ({
                            id: inc.incident_id || inc.id || Math.random().toString(),
                            lat: inc.latitude || inc.lat,
                            lon: inc.longitude || inc.lon
                        }));
                        AppState.MapData.setIncidents(mappedIncidents);
                    }
                } catch (error) {
                    console.error("[DEBUG] API Error:", error);
                }

                // 2. Initialize counters and output
                let count = 0;
                let summary = `# Analysis of Route: ${route.routeName}`;
                options.on_update?.(count, options.marker_ids.length);

                // --- PARALLEL PROCESSING ---
                // 3. Instead of a sequential 'for' loop, map all markers to an array of Promises
                const analysisPromises = markers.map(marker =>
                    this.analyze({
                        grid: marker.mgrs,
                        query: "Provide weather and piracy data for this location...",
                        marker_name: marker.name
                    }, init).then(result => {
                        options.on_update?.(++count, options.marker_ids.length);
                        return result.summary;
                    })
                );

                const summaries = await Promise.all(analysisPromises);
                
                // Assemble the final text
                summaries.forEach(text => {
                    summary += "\n---\n" + text;
                });

                // --- QUANTITATIVE MEASUREMENT: End Timer ---
                // This will print the total execution time (in ms) to your browser's F12 console
                console.timeEnd(`RouteAnalysis-${options.route_id}`);

                // 4. Return results.
                return { summary, route_id: options.route_id };
            }

            // currently unused and not working, paired to the publish_ui_sidebar method in data_processor
            public async getGridSections(grid: string): Promise<GridSections> {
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

            public async getPiracyIncidents(): Promise<any[]> {
                try {
                    const res = await fetch(`${API_BASE}/piracy/incidents`);

                    if(!res.ok) {
                        throw new Error(`Piracy incident request failed: ${res.status}`);
                    }

                    return await res.json();
                }   catch (error) {
                    console.error("Piracy incident API error:", error);
                    return [];
                }
            }
            public async getPiracyIncidentsInGeofence(
                coordinates: number[][]
            ): Promise<any[]> {
                try {
                    const res = await fetch(`${API_BASE}/piracy/incidents/geofence`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                        },
                        body: JSON.stringify({
                            coordinates,
                        }),
                    });

                    if (!res.ok) {
                        throw new Error(
                            `Geofence piracy incident request failed: ${res.status}`
                        );
                    }

                    return await res.json();
                } catch (error) {
                    console.error("Geofence piracy incident API error:", error);
                    return [];
                }
            }
        }

        globalThis.Endpoint ??= new Endpoint();
    }
}