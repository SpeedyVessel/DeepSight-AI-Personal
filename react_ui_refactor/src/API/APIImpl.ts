import { AnalyzeOptions, PollResponse, SidebarResponse } from './API';

// Use mock components in development mode
if(__MODE__ === "development") {
    const ERROR_CHANCE = 0.10;

    class MockEndpoint implements IEndpoint {
        public analyze(options: AnalyzeOptions, init?: any): Promise<PollResponse> {
            return new Promise((resolve) => {
                setTimeout(() => {
                    if(Math.random() <= ERROR_CHANCE) throw new Error("Mock API error");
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
            return new Promise((resolve) => {
                setTimeout(() => {
                    if(Math.random() <= ERROR_CHANCE) resolve({});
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