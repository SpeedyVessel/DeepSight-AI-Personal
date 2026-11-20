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
            public async analyze({grid, query, marker_name, marker_id, owner_route_id}: AnalyzeOptions, init: any = {}): Promise<PollResponse> {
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

                        es.onmessage = async (e) => {
                            console.log(`[SSE] Result received for job_id=${job_id}`)
                            clearTimeout(clientTimeout)
                            es.close()
                            const result = JSON.parse(e.data)
                            if (
                                grid &&
                                marker_id &&
                                owner_route_id
                            ) {
                                const [markerLon, markerLat] = mgrs.toPoint(grid);

                                const allNearbyIncidents =
                                    await this.getPiracyIncidentsNearMarker(
                                        markerLat,
                                        markerLon
                                    );

                                const nearbyIncidents =
                                    AppState.MapData.filterIncidentsByDate(
                                        allNearbyIncidents
                                    );

                                console.log(
                                    `[MARKER INCIDENTS] Database returned ${allNearbyIncidents.length} total incidents`
                                );

                                console.log(
                                    `[MARKER INCIDENTS] ${nearbyIncidents.length} incidents after date filter`
                                );

                                AppState.MapData.setMarkerPiracyIncidents(
                                    marker_id,
                                    nearbyIncidents
                                );

                                AppState.MapData.setIncidents(
                                    nearbyIncidents,
                                    marker_id,
                                    owner_route_id
                                );

                                console.log(
                                    `[MARKER INCIDENTS] Database returned ${nearbyIncidents.length} incidents within 25 km`
                                );

                                // Store ALL incident records for the popup
                                AppState.MapData.setMarkerPiracyIncidents(
                                    marker_id,
                                    nearbyIncidents
                                );

                                // Store plottable incidents for the small red map dots
                                AppState.MapData.setIncidents(
                                    nearbyIncidents,
                                    marker_id,
                                    owner_route_id
                                );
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
                AppState.MapData.clearIncidentsByRouteId(options.route_id);
                // 1. Gather route and marker data, and validate their existence.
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
                    
                    console.log("[DEBUG] Sending coordinates to backend:", routeCoordinates);

                    const allExactIncidents =
                        await this.getPiracyIncidentsNearRoute(
                            routeCoordinates
                        );

                    const exactIncidents =
                        AppState.MapData.filterIncidentsByDate(
                            allExactIncidents
                        );

                    console.log(
                        `[ROUTE INCIDENTS] Database returned ${allExactIncidents.length} total incidents`
                    );

                    console.log(
                        `[ROUTE INCIDENTS] ${exactIncidents.length} incidents after date filter`
                    );
                    console.log(
                        `[ROUTE INCIDENTS] Database returned ${exactIncidents.length} incidents within 50 km of the route`
                    );
                    console.log("[DEBUG] Received incidents from backend:", exactIncidents);
                    
                    if (exactIncidents && exactIncidents.length > 0) {
                        console.log(
                            "[DEBUG] Route-wide incidents found:",
                            exactIncidents
                        );

                        let incidentMarkersAdded = 0;

                        for (const incident of exactIncidents) {
                            const incidentLat =
                                incident.latitude ?? incident.lat;

                            const incidentLon =
                                incident.longitude ?? incident.lon;

                            if (incidentLat == null || incidentLon == null) {
                                continue;
                            }

                            let nearestMarker = markers[0];
                            let nearestDistance = Infinity;

                            for (const marker of markers) {
                                const latDiff = marker.lat - incidentLat;
                                const lonDiff = marker.lon - incidentLon;

                                const distance =
                                    latDiff * latDiff +
                                    lonDiff * lonDiff;

                                if (distance < nearestDistance) {
                                    nearestDistance = distance;
                                    nearestMarker = marker;
                                }
                            }

                            AppState.MapData.setIncidents(
                                [{
                                    ...incident,

                                    id:
                                        incident.incident_id ??
                                        incident.id ??
                                        crypto.randomUUID(),

                                    lat: incidentLat,
                                    lon: incidentLon
                                }],
                                nearestMarker.id,
                                nearestMarker.ownerRouteId
                            );

                            incidentMarkersAdded++;
                        }

                        console.log(
                            `[ROUTE INCIDENTS] Added ${incidentMarkersAdded} incident markers to the map`
                        );

                    } else {
                        console.warn(
                            "[DEBUG] Backend returned 0 incidents for this route."
                        );
                    const exactIncidents = await this.getPiracyIncidentsInGeofence(routeCoordinates);
                    
                    if (exactIncidents && exactIncidents.length > 0) {
                        const mappedIncidents = exactIncidents.map(inc => ({
                            id: inc.incident_id || inc.id || Math.random().toString(),
                            lat: inc.latitude || inc.lat,
                            lon: inc.longitude || inc.lon
                        }));
                        AppState.MapData.setIncidents(mappedIncidents);
                    }}
                } catch (error) {
                    console.error("[DEBUG] API Error:", error);
                }

                // 2. Initialize counters and output
                let count = 0;
                let summary = `# Analysis of Route: ${route.routeName}`;
                options.on_update?.(count, options.marker_ids.length);

                // 3. Sequentially analyze markers for the text summary.
                for(const marker of markers) {
                    console.log(
                        `[ROUTE] Starting analysis for ${marker.name || marker.mgrs} (${marker.id})`
                    );
                    const result = await this.analyze({
                        grid: marker.mgrs,
                        query: "Provide weather and piracy data for this location, if available. If no data is available, return an empty string. The top level header should start with '##'. ",
                        marker_name: marker.name,
                        marker_id: marker.id,
                        owner_route_id: marker.ownerRouteId
                    }, init);

                    console.log(
                        `[ROUTE] Finished analysis for ${marker.name || marker.mgrs} (${marker.id})`,
                        result
                    );

                    summary += "\n---\n" + result.summary;
                    options.on_update?.(++count, options.marker_ids.length);
                }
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

            public async getPiracyIncidentsNearRoute(
                coordinates: number[][]
            ): Promise<any[]> {
                try {
                    //Sends a request to the FastAPI endpoint
                    const res = await fetch(`${API_BASE}/piracy/incidents/route`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                        },

                        //The data sent to the backend
                        body: JSON.stringify({
                            coordinates,
                            //Adjustable search radius
                            radius_km: 25
                        }),
                    });

                    //Checks is FastAPI returned a successful HTTP response
                    if (!res.ok) {
                        throw new Error(
                            `Route piracy incident request failed: ${res.status}`
                        );
                    }

                    //If request succeeds, it converts FastAPI's JSON response into a JavaSccript
                    //array and returns those incidents
                    return await res.json();

                } catch (error) {
                    console.error(
                        "Route piracy incident API error:",
                        error
                    );
                    return [];
                }
            }
            public async getPiracyIncidentsNearMarker(latitude: number, longitude: number): Promise<any[]> {
                try {
                    //Sends a request to the FastAPI endpoint
                    const res = await fetch(`${API_BASE}/piracy/incidents/near`, {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json",
                        },

                        //Builds the data sent to FastAPI
                        body: JSON.stringify({
                            latitude,
                            longitude,
                            //An adjustable search radius
                            radius_km: 25
                        }),
                    });

                    //Checks if FastAPI successfully handled the request
                    if (!res.ok) {
                        throw new Error(
                            `Marker piracy incident request failed: ${res.status}`
                        );
                    }

                    //If request succeeded, convert the JSON response from FastAPI into a JavaScript array and returns it
                    return await res.json();

                //If anything breaks; connection issue, invalid response, etc. Prints error to the consolse
                //and returns an empty array instead of crashing the application
                } catch (error) {
                    console.error(
                        "Marker piracy incident API error:",
                        error
                    );
                    return [];
                }
            }
        }

        globalThis.Endpoint ??= new Endpoint();
    }
}