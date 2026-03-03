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
}

declare global {
    interface IEndpoint {
        // Given grid (coordinates) and the user question, returns the ai's response with metadata
        // Precondition: options.grid is a valid MGRS coordinate, query > 3 characters
        // Throws on error.
        analyze: (options: AnalyzeOptions, init?: any) => Promise<PollResponse>;

        // Get sidebar (json) data for a given grid (coordinates)
        // Precondition: grid is a valid MGRS coordinate
        // Returns empty object on error.
        getGridSections: (grid: string) => Promise<SidebarResponse | {}>;
    }

    var Endpoint: IEndpoint;
}

import 'APIImpl'; // side-effect import to set global.Endpoint, can be used in any file without explicit import