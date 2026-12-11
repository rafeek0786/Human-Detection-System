# Interview preparation

1. **What is HOG?** Histograms of oriented gradients encode shape; a linear SVM classifies sliding windows at multiple scales.
2. **What is the displayed confidence?** A native SVM decision margin, explicitly not a calibrated probability.
3. **How are duplicate boxes reduced?** Greedy score-ordered suppression with an IoU threshold0.4; original scores are preserved.
4. **What is the count?** Number of retained detections in one analyzed frame, not unique people across a video.
5. **How is FPS measured?** Actual native detection elapsed time; decoding/UI overhead is not included in inference FPS. Scan wall time is reported separately.
6. **How is it CPU-friendly?** Processing-width choices, frame stride, two OpenCV threads, OpenCL disabled and bounded duration/frames.
7. **Why is a video partial?** Caps keep resource use manageable. The UI/report disclose bounded coverage rather than implying complete analysis.
8. **What did tests prove?** Actual negative native inference/decoding plus controlled NMS/coordinate/cleanup regressions; not positive-person precision/recall.
9. **What are the weaknesses?** Occlusion, nonupright poses, distance, crowds, false positives and missing unique tracking. No safety-critical use without domain evaluation.
10. **What is the next improvement?** A properly licensed representative annotated validation set and measured detector tradeoffs, never fabricated benchmark scores.
