# Data and model card

No personal photographs, videos or identities are bundled. Synthetic demo inputs are generated geometric shapes with an explicit no-actual-people label. Negative-fixture tests execute the actual detector and video decoder; they do not measure human-detection precision/recall. Controlled bounding-box/NMS tests separately validate mathematics and score preservation.

Model: OpenCV default HOGDescriptor pedestrian SVM, bundled by its licensed dependency. No retraining/replacement or separately downloaded weight file. Metadata includes OpenCV version and an actual SHA256 of the coefficient vector. It targets upright pedestrian appearance, not every human pose. No general accuracy claim, calibrated confidence, face/identity inference or unique-person tracking.

Actual inputs require consent/lawful processing. Uploads are processed locally. Photos/last preview remain in memory; private video temporary copies are removed after processing. Exported history contains counts/times/scores/settings, not images or identities. Keep real media outside source-controlled/cloud folders. No automatic persistent recording or background surveillance.
