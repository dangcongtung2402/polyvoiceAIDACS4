package com.polyvoice.desktop;

import com.polyvoice.desktop.core.backend.BackendHealthService;
import com.polyvoice.desktop.features.dashboard.view.DashboardController;
import com.polyvoice.desktop.features.dashboard.viewmodel.DashboardViewModel;
import com.polyvoice.desktop.features.video.viewmodel.VideoViewModel;
import javafx.application.Application;
import javafx.fxml.FXMLLoader;
import javafx.scene.Scene;
import javafx.stage.Stage;

public final class PolyVoiceApp extends Application {
    private VideoViewModel videoViewModel;

    @Override
    public void start(Stage stage) throws Exception {
        DashboardViewModel viewModel = new DashboardViewModel(new BackendHealthService());
        videoViewModel = new VideoViewModel();
        viewModel.backendAddressProperty().addListener((observable, previous, current) -> videoViewModel.useBackend(current));
        FXMLLoader loader = new FXMLLoader(PolyVoiceApp.class.getResource("features/dashboard/view/dashboard.fxml"));
        loader.setControllerFactory(type -> type.cast(new DashboardController(viewModel, videoViewModel)));
        javafx.scene.Parent root = loader.load();
        Scene scene = new Scene(root, 1440, 810);
        DashboardController controller = loader.getController();
        controller.attach(scene);
        viewModel.refreshHealth(BackendHealthService.defaultBaseUrl());

        stage.setTitle(System.getProperty("polyvoice.windowTitle", "PolyVoice AI Desktop"));
        stage.setMinWidth(1080);
        stage.setMinHeight(650);
        stage.setScene(scene);
        stage.setOnHidden(event -> controller.stopPlayback());
        stage.show();
    }

    @Override
    public void stop() {
        if (videoViewModel != null) {
            videoViewModel.close();
        }
    }

    public static void main(String[] args) {
        launch(args);
    }
}
