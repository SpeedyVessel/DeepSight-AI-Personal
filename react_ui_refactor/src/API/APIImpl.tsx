import { AnalyzeOptions, PollResponse, SidebarResponse } from './API';

let initialized = false;

export default function Initialize() {
    if(initialized) return;
    initialized = true;

    // Use mock components in development mode
    if(__MODE__ === "development") {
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

        global.Endpoint ??= new MockEndpoint();
    }
    else if(__MODE__ === 'production') {
        const API_BASE = ''; // todo this should be set accordingly
        class Endpoint implements IEndpoint {
            public async analyze({grid, query}: AnalyzeOptions, init: any = {}): Promise<PollResponse> {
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
                    const maxAttempts = 240 // 60 seconds at 500ms intervals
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

                    throw new Error('Request timeout - no response after 60 seconds')
                } 
                catch (error) {
                    console.error('Analyze error:', error)
                    throw error
                }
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

        global.Endpoint ??= new Endpoint();
    }
}