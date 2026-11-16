package com.polyvoice.desktop;

import javafx.application.Application;
import javafx.fxml.FXMLLoader;
import javafx.scene.Scene;
import javafx.stage.Stage;

public final class PolyVoiceApp extends Application {
    @Override
    public void start(Stage stage) throws Exception {
        FXMLLoader loader = new FXMLLoader(PolyVoiceApp.class.getResource("dashboard.fxml"));
        Scene scene = new Scene(loader.load(), 1440, 810);
        DashboardController controller = loader.getController();
        controller.attach(scene, BackendHealthService.defaultBaseUrl());

        stage.setTitle("PolyVoice AI Desktop");
        stage.setMinWidth(1080);
        stage.setMinHeight(650);
        stage.setScene(scene);
        stage.show();
    }

    public static void main(String[] args) {
        launch(args);
    }
}
