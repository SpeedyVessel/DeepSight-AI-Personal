export type ApiBaseType = string;
export type GridType = string;
export type JobIdType = string;

export type FetchGridSectionsType = `${ApiBaseType}/grid/${GridType}/sections`;
export type AnalyzeType = `${ApiBaseType}/analyze`;
export type PollType = `${ApiBaseType}/results/${JobIdType}`;

// used inside analyze() to start the job
export interface AnalyzeResponse {
    job_id: JobIdType;
    status: 'QUEUED' | 'DONE' | string;
}

// final result of the job started by analyze(), acquired through polling
export interface PollResponse {
    grid: string;
    job_id: JobIdType;
    sections?: SidebarResponse;
    status: 'QUEUED' | 'DONE' | string;
    summary: string;
    updated_at: number;
}

// returned by GetGridSections()
export interface SidebarResponse {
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

// params of analyze() function
export interface AnalyzeOptions {
    grid: string;
    query: string;
    marker_name?: string;
}

// params of analyzeRoute() function
export interface AnalyzeRouteOptions {
    marker_ids: string[];
    route_id: string;
    on_update?: (completed_num: number, total_num: number) => void;
}

// immediate response of analyzeRoute() function
export interface AnalyzeRouteResponse {
    summary: string;
    route_id: string;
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
        getGridSections: (grid: string) => Promise<SidebarResponse | {}>;
    }

    var Endpoint: IEndpoint;
}