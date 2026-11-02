export type ApiBaseType = string;
export type GridType = string;
export type JobIdType = string;

export type FetchGridSectionsType = `${ApiBaseType}/grid/${GridType}/sections`;
export type AnalyzeType = `${ApiBaseType}/analyze`;
export type PollType = `${ApiBaseType}/results/${JobIdType}`;

// Used inside analyze() to start the job
export interface AnalyzeResponse {
    // Job ID from the backend.
    job_id: JobIdType;

    // Status of the analysis.
    status: 'QUEUED' | 'DONE' | string;
}

// Final result of the job started by analyze(), acquired through polling
export interface PollResponse {
    // The MGRS the response refers to.
    grid: string;

    // The job ID.
    job_id: JobIdType;

    // Weather and other data that was retrieved.
    sections?: GridSections;

    // Status of the analysis.
    status: 'QUEUED' | 'DONE' | string;

    // The LLM response.
    summary: string;

    // The time the response. was last updated.
    updated_at: number;
}

// Returned by GetGridSections(); contains various data about a coordinate.
export interface GridSections {
    weather?: { 
        data?: { 
            temperature_2m: number, 
            apparent_temperature: number, 
            visibility: number, 
            wind_speed_10m: number, 
            wind_gusts_10m: number  
        } 
    }
}

// Params of analyze() function.
export interface AnalyzeOptions {
    // The MGRS to analyze. Now optional for general queries.
    grid?: string;

    // The user prompt.
    query: string;

    // The optional user-supplied marker name to refer to the coordinates as.
    marker_name?: string;

    marker_id?: string;

    owner_route_id?: string;
}

// Params of analyzeRoute() function.
export interface AnalyzeRouteOptions {
    // The marker IDs to analyze.
    marker_ids: string[];

    // The route ID of the route being analyzed.
    route_id: string;

    // Callback invoked as `PollResponse`s come back for each marker.
    on_update?: (completed_num: number, total_num: number) => void;
}

// Return type of the analyzeRoute() function.
export interface AnalyzeRouteResponse {
    // The combined LLM responses.
    summary: string;

    // The route ID of the route that was analyzed.
    route_id: string;
}

// Returned by GetGridSections(); contains various data about a coordinate.
export interface GridSections {
    weather?: { 
        data?: { 
            temperature_2m: number, 
            apparent_temperature: number, 
            visibility: number, 
            wind_speed_10m: number, 
            wind_gusts_10m: number  
        } 
    },
    // NEW ADDITION:
    incidents?: { mgrs: string }[]
}

declare global {
    interface IEndpoint {
        // Given grid (coordinates) and the user question, returns the ai's response with metadata
        // Precondition: options.grid is a valid MGRS coordinate, query > 3 characters
        // Throws on error.
        analyze: (options: AnalyzeOptions, init?: any) => Promise<PollResponse>;

        // Given marker ids and route id, returns the analysis of each marker in the route.
        // TODO Can be massively improved with backend integration + llm summarization of gathered data.
        // Throws on error.
        analyzeRoute: (options: AnalyzeRouteOptions, init?: any) => Promise<AnalyzeRouteResponse>;

        // Get sidebar (json) data for a given grid (coordinates)
        // Precondition: grid is a valid MGRS coordinate
        // Returns empty object on error.
        getGridSections: (grid: string) => Promise<GridSections | {}>;

        getPiracyIncidents: () => Promise<any[]>;
    }

    var Endpoint: IEndpoint;
}