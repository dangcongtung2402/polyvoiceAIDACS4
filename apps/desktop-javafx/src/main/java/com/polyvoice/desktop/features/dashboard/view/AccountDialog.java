package com.polyvoice.desktop.features.dashboard.view;

import com.polyvoice.desktop.features.video.viewmodel.VideoViewModel;
import javafx.application.Platform;
import javafx.beans.value.ObservableBooleanValue;
import javafx.geometry.Insets;
import javafx.scene.Node;
import javafx.scene.Scene;
import javafx.scene.control.Button;
import javafx.scene.control.ButtonType;
import javafx.scene.control.Dialog;
import javafx.scene.control.Label;
import javafx.scene.control.PasswordField;
import javafx.scene.control.TextField;
import javafx.scene.control.ToggleButton;
import javafx.scene.layout.HBox;
import javafx.scene.layout.VBox;

final class AccountDialog extends Dialog<ButtonType> {
    AccountDialog(Scene owner, VideoViewModel viewModel) {
        initOwner(owner.getWindow());
        setTitle("Tài khoản PolyVoice AI");
        var pane = getDialogPane();
        pane.getStylesheets().setAll(owner.getRoot().getStylesheets());
        pane.getStyleClass().addAll("app", "parchment");
        pane.setPrefWidth(430);
        pane.getButtonTypes().setAll(ButtonType.CLOSE);
        Button close = (Button) pane.lookupButton(ButtonType.CLOSE);
        close.setText("Đóng");
        close.getStyleClass().add("paper-button");

        TextField email = new TextField();
        email.setId("login-email");
        PasswordField password = new PasswordField();
        password.setId("login-password");
        TextField displayName = new TextField();
        displayName.setId("login-name");
        VBox displayNameField = field("Tên hiển thị", displayName);

        ToggleButton register = new ToggleButton("Tạo tài khoản mới");
        register.getStyleClass().add("paper-button");
        showWhen(displayNameField, register.selectedProperty());
        Button submit = new Button("Đăng nhập");
        submit.setId("login-submit");
        submit.getStyleClass().add("primary-button");
        submit.setOnAction(event -> viewModel.signIn(email.getText(), password.getText(),
                register.isSelected() ? displayName.getText() : null));
        email.setOnAction(event -> password.requestFocus());
        password.setOnAction(event -> {
            if (register.isSelected()) displayName.requestFocus();
            else submit.fire();
        });
        displayName.setOnAction(event -> submit.fire());

        Label heading = new Label("Đăng nhập");
        heading.getStyleClass().add("panel-heading");
        register.selectedProperty().addListener((observable, previous, registering) -> {
            String action = registering ? "Đăng ký" : "Đăng nhập";
            heading.setText(action);
            submit.setText(action);
            register.setText(registering ? "Quay lại đăng nhập" : "Tạo tài khoản mới");
            viewModel.clearAuthenticationMessage();
        });

        Label feedback = new Label();
        feedback.setId("login-feedback");
        feedback.setWrapText(true);
        feedback.textProperty().bind(viewModel.authenticationMessageProperty());
        showWhen(feedback, feedback.textProperty().isNotEmpty());
        VBox fields = new VBox(9, field("Email", email), field("Mật khẩu", password), displayNameField,
                new HBox(8, submit, register));
        fields.disableProperty().bind(viewModel.busyProperty());
        VBox signedOut = new VBox(12, heading, fields, feedback);
        showWhen(signedOut, viewModel.nameProperty().isEmpty());

        Label currentAccount = new Label();
        currentAccount.getStyleClass().add("panel-heading");
        currentAccount.setWrapText(true);
        currentAccount.textProperty().bind(viewModel.nameProperty());
        Button signOut = new Button("Đăng xuất");
        signOut.getStyleClass().add("primary-button");
        signOut.disableProperty().bind(viewModel.busyProperty());
        signOut.setOnAction(event -> {
            viewModel.signOut();
            close();
        });
        VBox signedIn = new VBox(12, currentAccount, signOut);
        showWhen(signedIn, viewModel.nameProperty().isNotEmpty());

        VBox content = new VBox(signedOut, signedIn);
        content.setPadding(new Insets(14, 12, 6, 12));
        pane.setContent(content);
        setOnShowing(event -> {
            viewModel.clearAuthenticationMessage();
            if (viewModel.account() == null) Platform.runLater(email::requestFocus);
        });
        setOnHidden(event -> {
            email.clear();
            password.clear();
            displayName.clear();
            register.setSelected(false);
        });
        viewModel.nameProperty().addListener((observable, previous, current) -> {
            if (!current.isEmpty() && isShowing()) close();
        });
    }

    private static VBox field(String title, TextField input) {
        Label label = new Label(title);
        label.setLabelFor(input);
        input.setAccessibleText(title);
        return new VBox(4, label, input);
    }

    private static void showWhen(Node node, ObservableBooleanValue condition) {
        node.visibleProperty().bind(condition);
        node.managedProperty().bind(node.visibleProperty());
    }
}
