import * as mgrs from 'mgrs'

// Parts of an MGRS grid coordinate.
export interface MRGSParts {
    zone: number;
    band: string;
    square: string;
    e: string;
    n: string;
    precision: number;
    normalized: string;
}

const normalizeGrid = (s: string) => (s || '').replace(/\s+/g, ' ').trim().toUpperCase();

// Parses an MGRS string into its components (zone, band, square, easting, northing) and also provides a normalized version of the MGRS string.
export function parseMGRSParts(raw: string): MRGSParts | null {
    const s = normalizeGrid(raw)

    // Style: 32T KT 9876 5432  or  32TKT98765432
    const mConcat = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{2,10})$/)
    if (mConcat) {
        const zone = parseInt(mConcat[1], 10);
        if (zone < 1 || zone > 60) return null;

        const band = mConcat[2]
        const square = mConcat[3]
        const digits = mConcat[4]

        // total digits must be even and ≤ 10 (so 1–5 per e/n)
        if (digits.length % 2 !== 0 || digits.length > 10) return null

        const half = digits.length / 2
        const e = digits.slice(0, half)
        const n = digits.slice(half)

        return {
        zone,
        band,
        square,
        e,
        n,
        precision: e.length,
        normalized: `${zone}${band}${square}${e}${n}`,
        }
    }

    // Style: 32T KT 9876 5432 (split e/n)
    const mSplit = s.match(/^(\d{1,2})([C-HJ-NP-X])\s*([A-HJ-NP-Z]{2})\s*(\d{1,5})\s+(\d{1,5})$/)
    if (mSplit) {
        const zone = parseInt(mSplit[1], 10)
        if (zone < 1 || zone > 60) return null

        const band = mSplit[2]
        const square = mSplit[3]
        const e = mSplit[4]
        const n = mSplit[5]

        // must be equal length and 1–5 digits
        if (e.length !== n.length) return null
        if (e.length < 1 || e.length > 5) return null

        return {
        zone,
        band,
        square,
        e,
        n,
        precision: e.length,
        normalized: `${zone}${band}${square}${e}${n}`,
        }
    }

  return null
}

// Validates MGRS string.
export function isValidMGRS(raw: string): boolean {
    if(!raw || raw.length == 0) return false;
    
    try {
        const parsed = parseMGRSParts(raw)
        if (!parsed) return false

        const { normalized, precision } = parsed

        // Check: Can lon, lat be converted at all
        const [lon, lat] = mgrs.toPoint(normalized)

        if (!Number.isFinite(lat) || !Number.isFinite(lon)) return false

        //  MGRS typically covers approx -80 to +84 lat
        if (lat < -80 || lat > 84) return false

        // check: lat/lon → MGRS with same precision
        const roundTripped = mgrs.forward([lon, lat], precision)

        // normalize both forms
        const normIn = normalized.toUpperCase()
        const normOut = roundTripped.replace(/\s+/g, '').toUpperCase()

        return normIn === normOut
    } catch (err) {
        console.error('isValidMGRS error for input:', raw, err)
        return false
    }
}