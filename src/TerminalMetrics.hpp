#pragma once
#include <QObject>
#include <QProcess>
#include <QStandardPaths>
#include <QJsonDocument>

class TerminalMetrics : public QObject {
    Q_OBJECT
    QProcess sensor;
    bool pending = false;
public:
    explicit TerminalMetrics(QObject *parent = nullptr): QObject(parent) {
        connect(&sensor, &QProcess::readyReadStandardOutput, this, [this] {
            while (sensor.canReadLine()) {
                pending = false;
                const auto doc = QJsonDocument::fromJson(sensor.readLine());
                if (doc.isObject()) emit sample(doc.toVariant().toMap());
            }
        });
        connect(&sensor, &QProcess::errorOccurred, this, [this] { pending = false; });
    }
    ~TerminalMetrics() override {
        sensor.closeWriteChannel();
        if (sensor.state() != QProcess::NotRunning && !sensor.waitForFinished(150)) sensor.kill();
    }
    Q_INVOKABLE void poll() {
        if (sensor.state() == QProcess::NotRunning) {
            pending = false;
            const auto script = QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation)
                + "/we-native/metrics.py";
            sensor.start("/usr/bin/python3", {"-I", "-u", script});
        }
        if (!pending) pending = sensor.write("1\n") == 2;
    }
signals:
    void sample(QVariantMap data);
};
