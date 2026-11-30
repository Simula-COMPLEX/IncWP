import numpy as np
from scipy.signal import correlate, find_peaks


def calculateNumberOfPeaks(measurement):
    measurement = np.asarray(measurement, dtype=float).reshape(-1)
    neighborhoodSize = int(np.ceil(len(measurement) / 100)) + 1
    threshold = 0.01

    autocorrelation = correlate(measurement, measurement, mode="full")
    autocorrelation = autocorrelation / np.max(np.abs(autocorrelation))

    peaks, _ = find_peaks(autocorrelation, distance=neighborhoodSize)
    validPeaks = autocorrelation[peaks]
    validPeaks = validPeaks[validPeaks > threshold]

    numPeaks = max(len(validPeaks) - 1, 0)
    validPeaks = validPeaks[validPeaks != 1]

    return numPeaks, validPeaks
